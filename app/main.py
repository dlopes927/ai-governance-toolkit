"""AI Governance Toolkit: RACI matrices and policy gap analysis for ISO/IEC 42001 and SOC 2."""

import base64
import hashlib
import csv
import io
import json
import os
import re
import secrets
from datetime import date
from pathlib import Path

from urllib.parse import urlencode, urlsplit

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import access, db, embed, extract, reviews, rules, seed_data

BASE = Path(__file__).parent
APP_NAME = os.environ.get("APP_NAME", "AI Governance Toolkit")
READ_ONLY = os.environ.get("READ_ONLY", "false").lower() == "true"
AUTH_USER = os.environ.get("BASIC_AUTH_USER", "")
AUTH_PASSWORD = os.environ.get("BASIC_AUTH_PASSWORD", "")
REPO_URL = os.environ.get("REPO_URL", "")
DEMO_URL = os.environ.get("DEMO_URL", "")
PAGE_SIZE = 25
# Policy upload and matching. Always off in read-only mode (the public demo).
AUTOMATION = os.environ.get("AUTOMATION", "true").lower() == "true" and not READ_ONLY

MAX_BODY_BYTES = 256 * 1024
MAX_UPLOAD_BODY_BYTES = extract.MAX_UPLOAD_BYTES + 1024 * 1024  # file plus form fields
MAX_PASTE_CHARS = 200_000
UPLOAD_PATH = re.compile(r"^/assessments/\d+/reviews$")

# No interactive docs and no OpenAPI schema: nothing here is a public API.
app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")


def _asset_version() -> str:
    """Short hash of every static file, so each deploy gets fresh URLs and caches never serve stale CSS or JS."""
    digest = hashlib.sha256()
    for f in sorted((BASE / "static").rglob("*")):
        if f.is_file():
            digest.update(f.name.encode())
            digest.update(f.read_bytes())
    return digest.hexdigest()[:10]


ASSET_VERSION = _asset_version()
templates.env.globals.update(
    app_name=APP_NAME,
    read_only=READ_ONLY,
    repo_url=REPO_URL,
    demo_url=DEMO_URL,
    severities=seed_data.SEVERITIES,
    statuses=seed_data.STATUSES,
    severity_help=seed_data.SEVERITY_HELP,
    asset=lambda path: f"/static/{path}?v={ASSET_VERSION}",
    automation=AUTOMATION,
)

conn = db.connect()
db.init_db(conn, with_demo=os.environ.get("SEED_DEMO", "false").lower() == "true")
reviews.mark_interrupted(conn)


SECURITY_HEADERS = {
    # Inline styles are allowed for the progress bars' widths; scripts only from this site.
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def same_origin(request: Request) -> bool:
    """CSRF defence: only accept changes that come from this site's own pages."""
    site = request.headers.get("sec-fetch-site")
    if site:  # sent by all current browsers
        return site in ("same-origin", "none")
    source = request.headers.get("origin") or request.headers.get("referer")
    if not source:  # not a browser form or fetch (for example curl), so not a CSRF vector
        return True
    return urlsplit(source).netloc == request.headers.get("host", "")


def check_request(request: Request) -> Response | None:
    """Return an error response if the request must be refused, else None."""
    path = request.url.path
    if path == "/healthz" or path.startswith("/static"):
        return None
    if access.enabled() and not access.verify(request.headers.get("cf-access-jwt-assertion", "")):
        return HTMLResponse("Sign in through Cloudflare Access to use this app.", 403)
    limit = MAX_UPLOAD_BODY_BYTES if AUTOMATION and UPLOAD_PATH.match(path) else MAX_BODY_BYTES
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > limit:
        return HTMLResponse("That's too large. Files can be up to 5 MB.", 413)
    if AUTH_USER and AUTH_PASSWORD:
        ok = False
        header = request.headers.get("authorization", "")
        if header.startswith("Basic "):
            try:
                user, _, pw = base64.b64decode(header[6:]).decode().partition(":")
                ok = secrets.compare_digest(user, AUTH_USER) and secrets.compare_digest(pw, AUTH_PASSWORD)
            except Exception:
                ok = False
        if not ok:
            return Response("Authentication required", 401, {"WWW-Authenticate": 'Basic realm="aigov"'})
    if request.method not in ("GET", "HEAD"):
        if READ_ONLY:
            return HTMLResponse("This is a read-only demo. Changes are turned off.", 403)
        if not same_origin(request):
            return HTMLResponse("This change was blocked because it didn't come from this site.", 403)
    return None


@app.middleware("http")
async def guard(request: Request, call_next):
    response = check_request(request) or await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.path.startswith("/static/"):
        # Versioned URLs never change content, so they can be cached for a year; anything else must revalidate.
        versioned = request.query_params.get("v") == ASSET_VERSION
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if versioned else "no-cache"
    if request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    # Don't echo parser details or the submitted values back.
    return HTMLResponse("Some input was missing, malformed or too long. Go back and check the form.", 422)


def page(request: Request, name: str, **ctx):
    return templates.TemplateResponse(request, name, ctx)


def back(url: str):
    return RedirectResponse(url, status_code=303)


# ---------- helpers ----------

def get_or_404(sql: str, args: tuple):
    row = conn.execute(sql, args).fetchone()
    if not row:
        raise HTTPException(404)
    return row


def load_matrix(matrix_id: int) -> dict:
    matrix = get_or_404("SELECT * FROM raci_matrices WHERE id=?", (matrix_id,))
    roles = conn.execute("SELECT * FROM raci_roles WHERE matrix_id=? ORDER BY sort, id", (matrix_id,)).fetchall()
    tasks = conn.execute("SELECT * FROM raci_tasks WHERE matrix_id=? ORDER BY sort, id", (matrix_id,)).fetchall()
    cells = {
        (r["task_id"], r["role_id"]): r["value"]
        for r in conn.execute(
            "SELECT c.* FROM raci_cells c JOIN raci_tasks t ON t.id=c.task_id WHERE t.matrix_id=?", (matrix_id,)
        )
    }
    rows = []
    for t in tasks:
        values = [cells.get((t["id"], r["id"]), "") for r in roles]
        rows.append({"task": dict(t), "values": values, "issues": rules.check_raci_row(values)})
    signoffs = {
        s["role_id"]: dict(s)
        for s in conn.execute("SELECT * FROM raci_signoffs WHERE matrix_id=?", (matrix_id,))
    }
    role_names = [r["name"] for r in roles]
    summary = rules.raci_summary([r["values"] for r in rows], role_names)
    return {"matrix": dict(matrix), "roles": [dict(r) for r in roles], "rows": rows, "signoffs": signoffs, "summary": summary}


def load_items(assessment_id: int) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            """SELECT i.*, q.ref, q.domain, q.summary, q.crosswalk, q.evidence, q.framework_id, f.name AS framework
               FROM assessment_items i
               JOIN requirements q ON q.id=i.requirement_id
               JOIN frameworks f ON f.id=q.framework_id
               WHERE i.assessment_id=? ORDER BY f.id, q.sort""",
            (assessment_id,),
        )
    ]


def item_url(assessment_id: int, item_id: int) -> str:
    """Link back to an item on the gap analysis page it appears on (unfiltered)."""
    ids = [i["id"] for i in load_items(assessment_id)]
    page_no = ids.index(item_id) // PAGE_SIZE + 1 if item_id in ids else 1
    suffix = f"?page={page_no}" if page_no > 1 else ""
    return f"/assessments/{assessment_id}{suffix}#item-{item_id}"


def role_options() -> list[str]:
    names = [r["name"] for r in conn.execute("SELECT DISTINCT name FROM raci_roles ORDER BY name")]
    return sorted(set(names) | set(seed_data.DEFAULT_ROLES))


def csv_response(filename: str, header: list[str], rows: list[list]) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------- dashboard ----------

@app.get("/healthz")
def healthz():
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    matrices = []
    for m in conn.execute("SELECT id FROM raci_matrices ORDER BY id DESC"):
        data = load_matrix(m["id"])
        signed = sum(1 for s in data["signoffs"].values() if s["decision"] == "Approved")
        matrices.append({**data["matrix"], "summary": data["summary"], "signed": signed, "role_count": len(data["roles"])})
    assessments = []
    for a in conn.execute("SELECT * FROM assessments ORDER BY id DESC"):
        assessments.append({**dict(a), "metrics": rules.gap_metrics(load_items(a["id"]))})
    return page(request, "dashboard.html", matrices=matrices, assessments=assessments)


# ---------- RACI ----------

@app.get("/raci", response_class=HTMLResponse)
def raci_list(request: Request):
    return back("/#raci")


@app.post("/raci")
def raci_create(name: str = Form(..., max_length=200), description: str = Form("", max_length=1000), template: str = Form("yes", max_length=3)):
    matrix_id = db.create_matrix(conn, name.strip() or "Untitled matrix", description.strip(), template == "yes")
    return back(f"/raci/{matrix_id}")


@app.get("/raci/{matrix_id}", response_class=HTMLResponse)
def raci_detail(request: Request, matrix_id: int):
    return page(request, "raci.html", **load_matrix(matrix_id), today=date.today().isoformat())


@app.post("/raci/{matrix_id}/cell")
def raci_cell(matrix_id: int, task_id: int = Form(...), role_id: int = Form(...), value: str | None = Form(None, max_length=1)):
    get_or_404("SELECT 1 FROM raci_tasks WHERE id=? AND matrix_id=?", (task_id, matrix_id))
    get_or_404("SELECT 1 FROM raci_roles WHERE id=? AND matrix_id=?", (role_id, matrix_id))
    current = conn.execute("SELECT value FROM raci_cells WHERE task_id=? AND role_id=?", (task_id, role_id)).fetchone()
    new = value if value in rules.RACI_VALUES else rules.next_raci_value(current["value"] if current else "")
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO raci_cells (task_id, role_id, value) VALUES (?, ?, ?) "
            "ON CONFLICT (task_id, role_id) DO UPDATE SET value=excluded.value",
            (task_id, role_id, new),
        )
    data = load_matrix(matrix_id)
    row = next(r for r in data["rows"] if r["task"]["id"] == task_id)
    return JSONResponse({"value": new, "issues": row["issues"], "summary": data["summary"]})


@app.post("/raci/{matrix_id}/tasks")
def raci_add_task(matrix_id: int, task: str = Form(..., max_length=300), stage: str = Form("", max_length=50)):
    get_or_404("SELECT 1 FROM raci_matrices WHERE id=?", (matrix_id,))
    sort = conn.execute("SELECT COALESCE(MAX(sort), -1) + 1 FROM raci_tasks WHERE matrix_id=?", (matrix_id,)).fetchone()[0]
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO raci_tasks (matrix_id, task, stage, sort) VALUES (?, ?, ?, ?)",
            (matrix_id, task.strip(), stage.strip(), sort),
        )
    return back(f"/raci/{matrix_id}#matrix")


@app.post("/raci/{matrix_id}/tasks/{task_id}")
def raci_update_task(
    matrix_id: int,
    task_id: int,
    task: str = Form(..., max_length=300),
    stage: str = Form("", max_length=50),
    iso_ref: str = Form("", max_length=200),
    soc2_ref: str = Form("", max_length=200),
    justification: str = Form("", max_length=4000),
):
    get_or_404("SELECT 1 FROM raci_tasks WHERE id=? AND matrix_id=?", (task_id, matrix_id))
    with db.transaction(conn):
        conn.execute(
            "UPDATE raci_tasks SET task=?, stage=?, iso_ref=?, soc2_ref=?, justification=? WHERE id=?",
            (task.strip(), stage.strip(), iso_ref.strip(), soc2_ref.strip(), justification.strip(), task_id),
        )
    return back(f"/raci/{matrix_id}#task-{task_id}")


@app.post("/raci/{matrix_id}/tasks/{task_id}/delete")
def raci_delete_task(matrix_id: int, task_id: int):
    with db.transaction(conn):
        conn.execute("DELETE FROM raci_tasks WHERE id=? AND matrix_id=?", (task_id, matrix_id))
    return back(f"/raci/{matrix_id}#matrix")


@app.post("/raci/{matrix_id}/roles")
def raci_add_role(matrix_id: int, name: str = Form(..., max_length=200)):
    get_or_404("SELECT 1 FROM raci_matrices WHERE id=?", (matrix_id,))
    sort = conn.execute("SELECT COALESCE(MAX(sort), -1) + 1 FROM raci_roles WHERE matrix_id=?", (matrix_id,)).fetchone()[0]
    with db.transaction(conn):
        conn.execute("INSERT INTO raci_roles (matrix_id, name, sort) VALUES (?, ?, ?)", (matrix_id, name.strip(), sort))
    return back(f"/raci/{matrix_id}#roles")


@app.post("/raci/{matrix_id}/roles/{role_id}")
def raci_rename_role(matrix_id: int, role_id: int, name: str = Form(..., max_length=200)):
    with db.transaction(conn):
        conn.execute("UPDATE raci_roles SET name=? WHERE id=? AND matrix_id=?", (name.strip(), role_id, matrix_id))
    return back(f"/raci/{matrix_id}#roles")


@app.post("/raci/{matrix_id}/roles/{role_id}/delete")
def raci_delete_role(matrix_id: int, role_id: int):
    with db.transaction(conn):
        conn.execute("DELETE FROM raci_roles WHERE id=? AND matrix_id=?", (role_id, matrix_id))
    return back(f"/raci/{matrix_id}#roles")


@app.post("/raci/{matrix_id}/signoff/{role_id}")
def raci_signoff(
    matrix_id: int,
    role_id: int,
    person: str = Form("", max_length=200),
    decision: str = Form("", max_length=50),
    decided_on: str = Form("", max_length=10),
    comments: str = Form("", max_length=1000),
):
    get_or_404("SELECT 1 FROM raci_roles WHERE id=? AND matrix_id=?", (role_id, matrix_id))
    with db.transaction(conn):
        conn.execute(
            """INSERT INTO raci_signoffs (matrix_id, role_id, person, decision, decided_on, comments)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT (matrix_id, role_id) DO UPDATE SET person=excluded.person, decision=excluded.decision,
                 decided_on=excluded.decided_on, comments=excluded.comments""",
            (matrix_id, role_id, person.strip(), decision, decided_on, comments.strip()),
        )
    return back(f"/raci/{matrix_id}#signoff")


@app.post("/raci/{matrix_id}/delete")
def raci_delete(matrix_id: int):
    with db.transaction(conn):
        conn.execute("DELETE FROM raci_matrices WHERE id=?", (matrix_id,))
    return back("/")


@app.get("/raci/{matrix_id}/export.csv")
def raci_export(matrix_id: int):
    data = load_matrix(matrix_id)
    header = ["#", "Governance Task", "Lifecycle Stage"] + [r["name"] for r in data["roles"]] + [
        "ISO/IEC 42001 Ref", "SOC 2 Ref", "Check", "Justification"]
    rows = []
    for n, r in enumerate(data["rows"], 1):
        check = "; ".join(i["message"] for i in r["issues"]) or "OK"
        t = r["task"]
        rows.append([n, t["task"], t["stage"], *r["values"], t["iso_ref"], t["soc2_ref"], check, t["justification"]])
    return csv_response(f"raci-matrix-{matrix_id}.csv", header, rows)


# ---------- Gap analysis ----------

@app.post("/assessments")
def assessment_create(
    name: str = Form(..., max_length=200),
    policy_name: str = Form("", max_length=300),
    scope: str = Form("", max_length=2000),
    frameworks: list[str] = Form(...),
):
    valid = {f["id"] for f in seed_data.FRAMEWORKS}
    chosen = [f for f in frameworks if f in valid]
    if not chosen:
        raise HTTPException(400, "Choose at least one framework")
    aid = db.create_assessment(conn, name.strip() or "Untitled assessment", policy_name.strip(), scope.strip(), chosen)
    return back(f"/assessments/{aid}")


@app.get("/assessments/{assessment_id}", response_class=HTMLResponse)
def assessment_detail(
    request: Request,
    assessment_id: int,
    status: str = "",
    severity: str = "",
    framework: str = "",
    q: str = Query("", max_length=200),
    page_no: int = Query(1, alias="page", ge=1, le=1000),
):
    assessment = get_or_404("SELECT * FROM assessments WHERE id=?", (assessment_id,))
    items = load_items(assessment_id)
    metrics = rules.gap_metrics(items)
    shown = [
        i for i in items
        if (not status or i["status"] == status)
        and (not severity or i["severity"] == severity)
        and (not framework or i["framework_id"] == framework)
        and (not q or q.lower() in (i["ref"] + i["summary"] + i["domain"] + i["gap_description"]).lower())
    ]
    frameworks_in = sorted({(i["framework_id"], i["framework"]) for i in items})
    pages = max(1, -(-len(shown) // PAGE_SIZE))
    current = min(page_no, pages)
    start = (current - 1) * PAGE_SIZE
    filters = {"status": status, "severity": severity, "framework": framework, "q": q}
    query = urlencode({k: v for k, v in filters.items() if v})
    return page(
        request, "assessment.html", assessment=dict(assessment), items=shown[start:start + PAGE_SIZE],
        reviews=review_list(assessment_id),
        metrics=metrics, filters=filters, frameworks_in=frameworks_in, total=len(items),
        matched=len(shown), pager={"page": current, "pages": pages, "start": start + 1 if shown else 0,
                                   "end": min(start + PAGE_SIZE, len(shown)), "query": query},
    )


@app.get("/assessments/{assessment_id}/items/{item_id}", response_class=HTMLResponse)
def item_edit(request: Request, assessment_id: int, item_id: int):
    assessment = get_or_404("SELECT * FROM assessments WHERE id=?", (assessment_id,))
    item = next((i for i in load_items(assessment_id) if i["id"] == item_id), None)
    if not item:
        raise HTTPException(404)
    return page(request, "item.html", assessment=dict(assessment), item=item, owners=role_options(),
                back_url=item_url(assessment_id, item_id))


@app.post("/assessments/{assessment_id}/items/{item_id}")
def item_save(
    assessment_id: int,
    item_id: int,
    policy_section: str = Form("", max_length=300),
    current_state: str = Form("", max_length=4000),
    gap_description: str = Form("", max_length=4000),
    severity: str = Form("", max_length=20),
    owner: str = Form("", max_length=200),
    target_date: str = Form("", max_length=10),
    priority: str = Form("", max_length=6),
    status: str = Form("Not assessed", max_length=20),
    remediation_action: str = Form("", max_length=4000),
    rationale: str = Form("", max_length=2000),
):
    get_or_404("SELECT 1 FROM assessment_items WHERE id=? AND assessment_id=?", (item_id, assessment_id))
    if severity not in seed_data.SEVERITIES:
        severity = ""
    if status not in seed_data.STATUSES:
        raise HTTPException(400, "Unknown status")
    prio = int(priority) if priority.strip().isdigit() else None
    with db.transaction(conn):
        conn.execute(
            """UPDATE assessment_items SET policy_section=?, current_state=?, gap_description=?, severity=?, owner=?,
               target_date=?, priority=?, status=?, remediation_action=?, rationale=? WHERE id=?""",
            (policy_section.strip(), current_state.strip(), gap_description.strip(), severity, owner.strip(),
             target_date, prio, status, remediation_action.strip(), rationale.strip(), item_id),
        )
    return back(item_url(assessment_id, item_id))


@app.get("/assessments/{assessment_id}/backlog", response_class=HTMLResponse)
def backlog(request: Request, assessment_id: int):
    assessment = get_or_404("SELECT * FROM assessments WHERE id=?", (assessment_id,))
    items = rules.backlog_order(load_items(assessment_id))
    return page(request, "backlog.html", assessment=dict(assessment), items=items)


GAP_HEADER = ["Framework", "Control Domain", "Policy Section", "Control ID", "Control Description", "Current State",
              "Gap Description", "Severity Rating", "Owner", "Target Date", "Priority", "Status", "Crosswalk",
              "Evidence to Look For"]


@app.get("/assessments/{assessment_id}/export.csv")
def assessment_export(assessment_id: int):
    get_or_404("SELECT 1 FROM assessments WHERE id=?", (assessment_id,))
    rows = [[i["framework"], i["domain"], i["policy_section"], i["ref"], i["summary"], i["current_state"],
             i["gap_description"], i["severity"], i["owner"], i["target_date"], i["priority"] or "", i["status"],
             i["crosswalk"], i["evidence"]] for i in load_items(assessment_id)]
    return csv_response(f"gap-analysis-{assessment_id}.csv", GAP_HEADER, rows)


@app.get("/assessments/{assessment_id}/backlog.csv")
def backlog_export(assessment_id: int):
    get_or_404("SELECT 1 FROM assessments WHERE id=?", (assessment_id,))
    header = ["Backlog Item #", "Control ID", "Remediation Action", "Severity", "Assigned Policy Owner",
              "Recommended Sequence", "Governance Rationale", "Target Date", "Status"]
    rows = [[n, i["ref"], i["remediation_action"] or i["gap_description"], i["severity"], i["owner"], n,
             i["rationale"], i["target_date"], i["status"]]
            for n, i in enumerate(rules.backlog_order(load_items(assessment_id)), 1)]
    return csv_response(f"remediation-backlog-{assessment_id}.csv", header, rows)


@app.post("/assessments/{assessment_id}/delete")
def assessment_delete(assessment_id: int):
    with db.transaction(conn):
        conn.execute("DELETE FROM assessments WHERE id=?", (assessment_id,))
    return back("/")


# ---------- Policy reviews (upload or paste, instant matching) ----------

def require_automation():
    if not AUTOMATION:
        raise HTTPException(404)


def review_list(assessment_id: int) -> list[dict]:
    if not AUTOMATION:
        return []
    return [dict(r) for r in conn.execute(
        """SELECT r.id, r.title, r.status, r.created_at,
                  (SELECT COUNT(*) FROM review_suggestions s WHERE s.review_id=r.id AND s.decision='') AS pending
           FROM policy_reviews r WHERE r.assessment_id=? ORDER BY r.id DESC""",
        (assessment_id,),
    )]


@app.post("/assessments/{assessment_id}/reviews")
async def review_create(
    request: Request,
    background: BackgroundTasks,
    assessment_id: int,
    title: str = Form("", max_length=300),
    text: str = Form("", max_length=MAX_PASTE_CHARS),
    source: str = Form("file", max_length=10),
    file: UploadFile | None = File(None),
):
    require_automation()
    assessment = get_or_404("SELECT * FROM assessments WHERE id=?", (assessment_id,))
    filename = ""
    try:
        if source != "paste" and file is not None and file.filename:
            filename = os.path.basename(file.filename)[:200]
            data = await file.read(extract.MAX_UPLOAD_BYTES + 1)
            policy_text = extract.extract_text(filename, data)
            source = "upload"
        elif text.strip():
            policy_text = extract.clean(text)
            source = "paste"
            if len(policy_text) < 40:
                raise extract.ExtractError("Paste at least a few sentences of the policy.")
        else:
            raise extract.ExtractError("Choose a file or paste the policy text.")
    except extract.ExtractError as e:
        resp = page(request, "review_error.html", assessment=dict(assessment), message=str(e))
        resp.status_code = 400
        return resp
    finally:
        if file is not None:
            await file.close()
    title = title.strip() or (re.sub(r"\.[A-Za-z0-9]+$", "", filename) if filename else "") or assessment["policy_name"] or "Pasted policy"
    rid = reviews.create_review(conn, assessment_id, title, source, filename, policy_text)
    background.add_task(reviews.run_review, rid)
    return back(f"/assessments/{assessment_id}/reviews/{rid}")


def load_review(assessment_id: int, review_id: int) -> dict:
    review = dict(get_or_404("SELECT * FROM policy_reviews WHERE id=? AND assessment_id=?", (review_id, assessment_id)))
    review["info"] = json.loads(review["info"] or "{}")
    return review


@app.get("/assessments/{assessment_id}/reviews/{review_id}", response_class=HTMLResponse)
def review_detail(
    request: Request,
    assessment_id: int,
    review_id: int,
    status: str = Query("", max_length=20),
    confidence: str = Query("", max_length=10),
    decision: str = Query("", max_length=10),
    q: str = Query("", max_length=200),
):
    require_automation()
    assessment = get_or_404("SELECT * FROM assessments WHERE id=?", (assessment_id,))
    review = load_review(assessment_id, review_id)
    items = reviews.load_suggestions(conn, review_id)
    decision_key = {"waiting": "", "accepted": "accepted", "dismissed": "dismissed"}
    shown = [
        s for s in items
        if (not status or s["status"] == status)
        and (not confidence or s["confidence"] == confidence)
        and (decision not in decision_key or s["decision"] == decision_key[decision])
        and (not q or q.lower() in (s["ref"] + s["summary"] + s["domain"] + s["current_state"] + s["gap_description"]).lower())
    ]
    counts = {
        "total": len(items),
        "covered": sum(1 for s in items if s["status"] == "Covered"),
        "partial": sum(1 for s in items if s["status"] == "Partial"),
        "gap": sum(1 for s in items if s["status"] == "Gap"),
        "waiting": sum(1 for s in items if not s["decision"]),
        "confident": sum(1 for s in items if not s["decision"] and s["confidence"] == "High"
                         and s["item_status"] == "Not assessed"),
    }
    filters = {"status": status, "confidence": confidence, "decision": decision, "q": q}
    return page(request, "review.html", assessment=dict(assessment), review=review, items=shown, counts=counts,
                filters=filters, matched=len(shown), embed_on=embed.enabled())


def review_back(assessment_id: int, review_id: int, sid: int | None = None) -> RedirectResponse:
    return back(f"/assessments/{assessment_id}/reviews/{review_id}" + (f"#s-{sid}" if sid else ""))


def get_suggestion(assessment_id: int, review_id: int, sid: int):
    load_review(assessment_id, review_id)
    return get_or_404("SELECT * FROM review_suggestions WHERE id=? AND review_id=?", (sid, review_id))


@app.post("/assessments/{assessment_id}/reviews/{review_id}/suggestions/{sid}/{action}")
def review_decide(assessment_id: int, review_id: int, sid: int, action: str, then: str = Form("", max_length=10)):
    require_automation()
    s = get_suggestion(assessment_id, review_id, sid)
    if action == "accept":
        reviews.accept(conn, sid)
        if then == "edit":
            return back(f"/assessments/{assessment_id}/items/{s['item_id']}")
    elif action == "dismiss":
        reviews.dismiss(conn, sid)
    elif action == "undo":
        reviews.undo(conn, sid)
    else:
        raise HTTPException(404)
    return review_back(assessment_id, review_id, sid)


@app.post("/assessments/{assessment_id}/reviews/{review_id}/accept-confident")
def review_accept_confident(assessment_id: int, review_id: int):
    require_automation()
    load_review(assessment_id, review_id)
    reviews.accept_confident(conn, review_id)
    return review_back(assessment_id, review_id)


@app.post("/assessments/{assessment_id}/reviews/{review_id}/rerun")
def review_rerun(background: BackgroundTasks, assessment_id: int, review_id: int):
    require_automation()
    if load_review(assessment_id, review_id)["status"] != "failed":
        return review_back(assessment_id, review_id)
    with db.transaction(conn):
        conn.execute("UPDATE policy_reviews SET status='processing', error='' WHERE id=?", (review_id,))
    background.add_task(reviews.run_review, review_id)
    return review_back(assessment_id, review_id)


@app.post("/assessments/{assessment_id}/reviews/{review_id}/delete")
def review_delete(assessment_id: int, review_id: int):
    require_automation()
    with db.transaction(conn):
        conn.execute("DELETE FROM policy_reviews WHERE id=? AND assessment_id=?", (review_id, assessment_id))
    return back(f"/assessments/{assessment_id}")


# ---------- Frameworks ----------

@app.get("/frameworks", response_class=HTMLResponse)
def frameworks(request: Request):
    fws = []
    for f in conn.execute("SELECT * FROM frameworks ORDER BY id"):
        reqs = conn.execute("SELECT * FROM requirements WHERE framework_id=? ORDER BY sort", (f["id"],)).fetchall()
        fws.append({**dict(f), "requirements": [dict(r) for r in reqs]})
    return page(request, "frameworks.html", frameworks=fws)
