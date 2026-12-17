"""SQLite storage. One file, no ORM, easy to back up."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date

from . import seed_data

SCHEMA = """
CREATE TABLE IF NOT EXISTS frameworks (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS requirements (
    id INTEGER PRIMARY KEY,
    framework_id TEXT NOT NULL REFERENCES frameworks(id),
    ref TEXT NOT NULL,
    domain TEXT NOT NULL,
    summary TEXT NOT NULL,
    crosswalk TEXT NOT NULL DEFAULT '',
    evidence TEXT NOT NULL DEFAULT '',
    default_owner TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL,
    UNIQUE (framework_id, ref)
);
CREATE TABLE IF NOT EXISTS raci_matrices (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS raci_roles (
    id INTEGER PRIMARY KEY,
    matrix_id INTEGER NOT NULL REFERENCES raci_matrices(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    sort INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS raci_tasks (
    id INTEGER PRIMARY KEY,
    matrix_id INTEGER NOT NULL REFERENCES raci_matrices(id) ON DELETE CASCADE,
    task TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT '',
    iso_ref TEXT NOT NULL DEFAULT '',
    soc2_ref TEXT NOT NULL DEFAULT '',
    justification TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS raci_cells (
    task_id INTEGER NOT NULL REFERENCES raci_tasks(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES raci_roles(id) ON DELETE CASCADE,
    value TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (task_id, role_id)
);
CREATE TABLE IF NOT EXISTS raci_signoffs (
    id INTEGER PRIMARY KEY,
    matrix_id INTEGER NOT NULL REFERENCES raci_matrices(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES raci_roles(id) ON DELETE CASCADE,
    person TEXT NOT NULL DEFAULT '',
    decision TEXT NOT NULL DEFAULT '',
    decided_on TEXT NOT NULL DEFAULT '',
    comments TEXT NOT NULL DEFAULT '',
    UNIQUE (matrix_id, role_id)
);
CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    policy_name TEXT NOT NULL DEFAULT '',
    scope TEXT NOT NULL DEFAULT '',
    created_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assessment_items (
    id INTEGER PRIMARY KEY,
    assessment_id INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    requirement_id INTEGER NOT NULL REFERENCES requirements(id),
    policy_section TEXT NOT NULL DEFAULT '',
    current_state TEXT NOT NULL DEFAULT '',
    gap_description TEXT NOT NULL DEFAULT '',
    severity TEXT NOT NULL DEFAULT '',
    owner TEXT NOT NULL DEFAULT '',
    target_date TEXT NOT NULL DEFAULT '',
    priority INTEGER,
    status TEXT NOT NULL DEFAULT 'Not assessed',
    remediation_action TEXT NOT NULL DEFAULT '',
    rationale TEXT NOT NULL DEFAULT '',
    UNIQUE (assessment_id, requirement_id)
);
CREATE TABLE IF NOT EXISTS policy_reviews (
    id INTEGER PRIMARY KEY,
    assessment_id INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    source TEXT NOT NULL,
    filename TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'processing',
    info TEXT NOT NULL DEFAULT '{}',
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_suggestions (
    id INTEGER PRIMARY KEY,
    review_id INTEGER NOT NULL REFERENCES policy_reviews(id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES assessment_items(id) ON DELETE CASCADE,
    ref TEXT NOT NULL,
    status TEXT NOT NULL,
    confidence TEXT NOT NULL,
    policy_section TEXT NOT NULL DEFAULT '',
    current_state TEXT NOT NULL DEFAULT '',
    gap_description TEXT NOT NULL DEFAULT '',
    severity TEXT NOT NULL DEFAULT '',
    remediation_action TEXT NOT NULL DEFAULT '',
    rationale TEXT NOT NULL DEFAULT '',
    evidence TEXT NOT NULL DEFAULT '{}',
    decision TEXT NOT NULL DEFAULT '',
    previous TEXT NOT NULL DEFAULT '',
    decided_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_suggestions_review ON review_suggestions(review_id);
CREATE TABLE IF NOT EXISTS embedding_cache (
    key TEXT PRIMARY KEY,
    vector BLOB NOT NULL
);
"""


def db_path() -> str:
    return os.environ.get("DATABASE_PATH", "data/aigov.db")


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or db_path()
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection):
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_db(conn: sqlite3.Connection, with_demo: bool = False) -> None:
    conn.executescript(SCHEMA)
    with transaction(conn):
        for fw in seed_data.FRAMEWORKS:
            conn.execute(
                "INSERT OR IGNORE INTO frameworks (id, name, description) VALUES (?, ?, ?)",
                (fw["id"], fw["name"], fw["description"]),
            )
        for fw_id, rows in (("iso42001", seed_data.ISO_42001), ("soc2", seed_data.SOC2_CC)):
            for i, (ref, domain, summary, cross, evidence, owner) in enumerate(rows):
                conn.execute(
                    """INSERT INTO requirements
                       (framework_id, ref, domain, summary, crosswalk, evidence, default_owner, sort)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT (framework_id, ref) DO UPDATE SET
                         domain=excluded.domain, summary=excluded.summary, crosswalk=excluded.crosswalk,
                         evidence=excluded.evidence, default_owner=excluded.default_owner, sort=excluded.sort""",
                    (fw_id, ref, domain, summary, cross, evidence, owner, i),
                )
    if with_demo and not conn.execute("SELECT 1 FROM raci_matrices LIMIT 1").fetchone():
        seed_demo(conn)


def create_matrix(conn, name: str, description: str = "", from_template: bool = True) -> int:
    with transaction(conn):
        cur = conn.execute(
            "INSERT INTO raci_matrices (name, description, created_on) VALUES (?, ?, ?)",
            (name, description, date.today().isoformat()),
        )
        matrix_id = cur.lastrowid
        role_ids = {}
        for i, role in enumerate(seed_data.DEFAULT_ROLES):
            role_ids[role] = conn.execute(
                "INSERT INTO raci_roles (matrix_id, name, sort) VALUES (?, ?, ?)", (matrix_id, role, i)
            ).lastrowid
        if from_template:
            for i, (task, stage, cells, iso, soc2, why) in enumerate(seed_data.RACI_TEMPLATE):
                task_id = conn.execute(
                    """INSERT INTO raci_tasks (matrix_id, task, stage, iso_ref, soc2_ref, justification, sort)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (matrix_id, task, stage, iso, soc2, why, i),
                ).lastrowid
                for role, value in cells.items():
                    conn.execute(
                        "INSERT INTO raci_cells (task_id, role_id, value) VALUES (?, ?, ?)",
                        (task_id, role_ids[role], value),
                    )
    return matrix_id


def create_assessment(conn, name: str, policy_name: str, scope: str, framework_ids: list[str]) -> int:
    with transaction(conn):
        assessment_id = conn.execute(
            "INSERT INTO assessments (name, policy_name, scope, created_on) VALUES (?, ?, ?, ?)",
            (name, policy_name, scope, date.today().isoformat()),
        ).lastrowid
        placeholders = ",".join("?" for _ in framework_ids)
        # Only "?" placeholders are interpolated below; the values are bound parameters.
        reqs = conn.execute(
            f"SELECT id, default_owner FROM requirements WHERE framework_id IN ({placeholders})",  # nosec B608
            framework_ids,
        ).fetchall()
        for req in reqs:
            conn.execute(
                "INSERT INTO assessment_items (assessment_id, requirement_id, owner) VALUES (?, ?, ?)",
                (assessment_id, req["id"], req["default_owner"]),
            )
    return assessment_id


def seed_demo(conn) -> None:
    """Sample data for a public demo. Fictional organization and findings."""
    create_matrix(conn, "Customer support AI assistant", "Example matrix for an internal generative AI assistant.")
    aid = create_assessment(
        conn,
        "AI policy review (example)",
        "Information Security Policy v3 (fictional)",
        "Example review of a security policy that predates the organization's AI use.",
        ["iso42001", "soc2"],
    )
    findings = {
        "A.2.2": ("Section 1: Purpose", "The policy covers information security only and never mentions AI.", "No approved AI policy sets direction for how AI is built or used.", "Critical", 1, "Gap",
                  "Draft an AI policy, approved by leadership, covering principles, acceptable use, roles and review cycle.", "Everything else depends on this: without a policy there is nothing to assess AI use against."),
        "A.8.4": ("Section 8: Incident management", "Incidents are defined as data breaches only.", "Harmful or wrong AI outputs are not treated as incidents, so they have no escalation path.", "Critical", 2, "Gap",
                  "Extend the incident procedure to cover AI incidents: definition, reporting channel, roles, pause or rollback steps and post-incident review.", "Harm from AI outputs can reach users before anyone notices, so detection and response must exist before launch."),
        "A.6.2.4": ("Section 9: Change control", "Changes need a description, business reason and rollback plan.", "No acceptance criteria or validation before an AI model or prompt change is released.", "Significant", 3, "Partial",
                  "Add AI-specific test and sign-off steps to change control, with the model owner approving results.", "Existing change control is a good base, so this is an extension rather than a new process."),
        "A.6.2.7": ("", "No requirement to document AI systems.", "No model documentation of purpose, limitations or training data.", "Significant", 4, "Gap",
                  "Create a model documentation standard and keep it updated through change control.", "Likely audit finding and makes safe use harder, but no direct harm on its own."),
        "CC6.8": ("Section 6: Approved software", "Only approved software may be installed.", "Browser-based AI tools are not covered by the approved software list.", "Advisory", 5, "Partial",
                  "Add AI tools to the approved software list and monitor for unapproved ones.", "Closes a common shadow-AI route with little effort."),
        "A.3.2": ("Section 2: Roles", "Security roles are defined.", "AI roles and accountability are not yet formally approved.", "Significant", 6, "In remediation",
                  "Get sign-off on the AI RACI matrix.", "RACI drafted and awaiting sponsor approval."),
        "CC1.3": ("Section 2: Roles", "Reporting lines and authority are documented.", "", "", None, "Covered", "", ""),
        "CC7.1": ("Section 7: Vulnerability management", "Monthly scans cover all hosts.", "", "", None, "Covered", "", ""),
        "CC9.2": ("Section 10: Third parties", "Vendors are assessed before onboarding.", "", "", None, "Covered", "", ""),
    }
    with transaction(conn):
        for ref, (section, current, gap, sev, prio, status, action, why) in findings.items():
            conn.execute(
                """UPDATE assessment_items SET policy_section=?, current_state=?, gap_description=?, severity=?,
                   priority=?, status=?, remediation_action=?, rationale=?
                   WHERE assessment_id=? AND requirement_id IN (SELECT id FROM requirements WHERE ref=?)""",
                (section, current, gap, sev, prio, status, action, why, aid, ref),
            )
