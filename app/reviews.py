"""Policy reviews: store an uploaded policy, run instant matching, apply accepted suggestions.

Nothing reaches the gap analysis until a person accepts it. Accepting saves the
item's previous values so it can be undone.
"""

import json
from datetime import datetime, timezone

from . import db, embed, matcher

APPLIED_FIELDS = ("status", "policy_section", "current_state", "gap_description", "severity",
                  "remediation_action", "rationale")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def create_review(conn, assessment_id: int, title: str, source: str, filename: str, text: str) -> int:
    with db.transaction(conn):
        return conn.execute(
            """INSERT INTO policy_reviews (assessment_id, title, source, filename, text, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (assessment_id, title, source, filename, text, now()),
        ).lastrowid


def mark_interrupted(conn) -> None:
    """A restart mid-review leaves it 'processing' forever; flag it so it can be run again."""
    with db.transaction(conn):
        conn.execute("UPDATE policy_reviews SET status='failed', error='Interrupted by a restart. Run it again.' "
                     "WHERE status='processing'")


def run_review(review_id: int, path: str | None = None) -> None:
    """Background job: match the policy against the assessment's requirements and store suggestions."""
    conn = db.connect(path)
    try:
        review = conn.execute("SELECT * FROM policy_reviews WHERE id=?", (review_id,)).fetchone()
        if not review:
            return
        rows = conn.execute(
            """SELECT i.id AS item_id, i.status, q.ref, q.summary, q.framework_id
               FROM assessment_items i JOIN requirements q ON q.id=i.requirement_id
               WHERE i.assessment_id=? ORDER BY q.framework_id, q.sort""",
            (review["assessment_id"],),
        ).fetchall()
        reqs = [matcher.Requirement(r["ref"], r["summary"], r["framework_id"], r["item_id"], r["status"]) for r in rows]
        suggestions, info = matcher.analyze(review["text"], review["title"], reqs, embed.make_embedder(conn))
        if embed.enabled() and info["method"] == "words":
            info["note"] += " The meaning model wasn't reachable, so this used word matching only."
        with db.transaction(conn):
            conn.execute("DELETE FROM review_suggestions WHERE review_id=?", (review_id,))
            for s in suggestions:
                conn.execute(
                    """INSERT INTO review_suggestions (review_id, item_id, ref, status, confidence, policy_section,
                       current_state, gap_description, severity, remediation_action, rationale, evidence)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (review_id, s["item_id"], s["ref"], s["status"], s["confidence"], s["policy_section"],
                     s["current_state"], s["gap_description"], s["severity"], s["remediation_action"],
                     s["rationale"], json.dumps(s["evidence"])),
                )
            conn.execute("UPDATE policy_reviews SET status='ready', info=?, error='' WHERE id=?",
                         (json.dumps(info), review_id))
    except Exception:
        with db.transaction(conn):
            conn.execute("UPDATE policy_reviews SET status='failed', error=? WHERE id=?",
                         ("Something went wrong while matching. Try again, or paste the text instead.", review_id))
    finally:
        conn.close()


def load_suggestions(conn, review_id: int) -> list[dict]:
    out = []
    for r in conn.execute(
        """SELECT s.*, q.summary, q.domain, q.framework_id, i.status AS item_status
           FROM review_suggestions s
           JOIN assessment_items i ON i.id=s.item_id
           JOIN requirements q ON q.id=i.requirement_id
           WHERE s.review_id=? ORDER BY s.id""",
        (review_id,),
    ):
        d = dict(r)
        d["evidence"] = json.loads(d["evidence"] or "{}")
        out.append(d)
    return out


def accept(conn, suggestion_id: int) -> None:
    s = conn.execute("SELECT * FROM review_suggestions WHERE id=?", (suggestion_id,)).fetchone()
    if not s or s["decision"] == "accepted":
        return
    item = conn.execute("SELECT * FROM assessment_items WHERE id=?", (s["item_id"],)).fetchone()
    previous = json.dumps({f: item[f] for f in APPLIED_FIELDS})
    with db.transaction(conn):
        conn.execute(
            """UPDATE assessment_items SET status=?, policy_section=?, current_state=?, gap_description=?,
               severity=?, remediation_action=?, rationale=? WHERE id=?""",
            (s["status"], s["policy_section"], s["current_state"], s["gap_description"], s["severity"],
             s["remediation_action"], s["rationale"], s["item_id"]),
        )
        conn.execute("UPDATE review_suggestions SET decision='accepted', previous=?, decided_at=? WHERE id=?",
                     (previous, now(), suggestion_id))


def dismiss(conn, suggestion_id: int) -> None:
    with db.transaction(conn):
        conn.execute("UPDATE review_suggestions SET decision='dismissed', decided_at=? WHERE id=? AND decision=''",
                     (now(), suggestion_id))


def undo(conn, suggestion_id: int) -> None:
    s = conn.execute("SELECT * FROM review_suggestions WHERE id=?", (suggestion_id,)).fetchone()
    if not s or not s["decision"]:
        return
    with db.transaction(conn):
        if s["decision"] == "accepted" and s["previous"]:
            prev = json.loads(s["previous"])
            conn.execute(
                """UPDATE assessment_items SET status=?, policy_section=?, current_state=?, gap_description=?,
                   severity=?, remediation_action=?, rationale=? WHERE id=?""",
                tuple(prev[f] for f in APPLIED_FIELDS) + (s["item_id"],),
            )
        conn.execute("UPDATE review_suggestions SET decision='', previous='', decided_at='' WHERE id=?", (suggestion_id,))


def accept_confident(conn, review_id: int) -> int:
    """Accept every High-confidence suggestion whose control hasn't been assessed yet. Returns the count."""
    rows = conn.execute(
        """SELECT s.id FROM review_suggestions s JOIN assessment_items i ON i.id=s.item_id
           WHERE s.review_id=? AND s.decision='' AND s.confidence='High' AND i.status='Not assessed'""",
        (review_id,),
    ).fetchall()
    for r in rows:
        accept(conn, r["id"])
    return len(rows)
