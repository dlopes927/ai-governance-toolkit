import importlib
import os

import pytest
from fastapi.testclient import TestClient

from app import rules, seed_data


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("SEED_DEMO", "true")
    monkeypatch.delenv("READ_ONLY", raising=False)
    import app.main as main
    importlib.reload(main)
    return TestClient(main.app)


# ---------- rules ----------

def test_raci_row_needs_exactly_one_accountable():
    assert rules.check_raci_row(["A", "R", "C", "I"]) == []
    assert "No Accountable owner" in [i["message"] for i in rules.check_raci_row(["R", "C", "I", ""])]
    two_a = rules.check_raci_row(["A", "A", "R", ""])
    assert any("exactly one" in i["message"] for i in two_a)


def test_raci_row_needs_a_responsible():
    issues = rules.check_raci_row(["A", "C", "I", ""])
    assert [i["message"] for i in issues] == ["Nobody is Responsible for doing the work"]


def test_raci_warns_on_too_many_consulted():
    issues = rules.check_raci_row(["A", "R", "C", "C", "C", "C"])
    assert issues and issues[0]["level"] == "warning"


def test_raci_cell_cycles():
    assert [rules.next_raci_value(v) for v in ["", "R", "A", "C", "I"]] == ["R", "A", "C", "I", ""]


def test_template_rows_are_all_valid():
    for task, _stage, cells, *_ in seed_data.RACI_TEMPLATE:
        values = [cells.get(r, "") for r in seed_data.DEFAULT_ROLES]
        assert rules.check_raci_row(values) == [], task


def test_gap_metrics_and_backlog_order():
    items = [
        {"ref": "A", "status": "Covered", "severity": "", "priority": None},
        {"ref": "B", "status": "Gap", "severity": "Advisory", "priority": 1},
        {"ref": "C", "status": "Gap", "severity": "Critical", "priority": 2},
        {"ref": "D", "status": "Partial", "severity": "Critical", "priority": 1},
        {"ref": "E", "status": "Not assessed", "severity": "", "priority": None},
    ]
    m = rules.gap_metrics(items)
    assert m["total"] == 5 and m["assessed"] == 4 and m["covered"] == 1
    assert m["open"] == 3 and m["critical_open"] == 2 and m["coverage_pct"] == 20
    assert [i["ref"] for i in rules.backlog_order(items)] == ["D", "C", "B"]


def test_seed_counts():
    annex_a = [r for r in seed_data.ISO_42001 if r[0].startswith("A.")]
    assert len(annex_a) == 38
    assert len(seed_data.SOC2_CC) == 33


# ---------- web ----------

def test_pages_render(client):
    for url in ["/", "/frameworks", "/raci/1", "/assessments/1", "/assessments/1/backlog", "/healthz"]:
        assert client.get(url).status_code == 200, url


def test_toggle_raci_cell_updates_checks(client):
    page = client.get("/raci/1").text
    assert "rows to fix" in client.get("/").text.lower()
    # Role 1 is Executive Leadership, task 1 is "Approve AI governance policy" (A).
    r = client.post("/raci/1/cell", data={"task_id": 1, "role_id": 1})
    body = r.json()
    assert body["value"] == "C"
    assert any(i["message"] == "No Accountable owner" for i in body["issues"])
    assert body["summary"]["errors"] == 1
    assert "Approve AI governance policy" in page


def test_create_matrix_and_assessment(client):
    r = client.post("/raci", data={"name": "Blank", "template": "no"}, follow_redirects=False)
    assert r.status_code == 303
    r = client.post("/assessments", data={"name": "ISO only", "frameworks": ["iso42001"]}, follow_redirects=False)
    aid = r.headers["location"].rsplit("/", 1)[1]
    page = client.get(f"/assessments/{aid}?page=2").text
    assert "A.10.4</a>" in page and "CC6.8</a>" not in page
    assert "Showing 26–45 of 45" in page


def test_save_item_and_export(client):
    r = client.post(
        "/assessments/1/items/1",
        data={"status": "Gap", "severity": "Critical", "priority": "1", "gap_description": "No scope statement"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    csv_text = client.get("/assessments/1/export.csv").text
    assert "No scope statement" in csv_text
    assert "No scope statement" in client.get("/assessments/1/backlog.csv").text


def test_read_only_blocks_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "ro.db"))
    monkeypatch.setenv("READ_ONLY", "true")
    monkeypatch.setenv("SEED_DEMO", "true")
    import app.main as main
    importlib.reload(main)
    c = TestClient(main.app)
    assert c.get("/raci/1").status_code == 200
    assert c.post("/raci/1/cell", data={"task_id": 1, "role_id": 1}).status_code == 403
    monkeypatch.setenv("READ_ONLY", "false")
    importlib.reload(main)


def test_basic_auth(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("BASIC_AUTH_USER", "admin")
    monkeypatch.setenv("BASIC_AUTH_PASSWORD", "s3cret")
    import app.main as main
    importlib.reload(main)
    c = TestClient(main.app)
    assert c.get("/").status_code == 401
    assert c.get("/", auth=("admin", "s3cret")).status_code == 200
    assert c.get("/healthz").status_code == 200
    monkeypatch.delenv("BASIC_AUTH_USER")
    monkeypatch.delenv("BASIC_AUTH_PASSWORD")
    importlib.reload(main)


# ---------- security hardening ----------

def test_openapi_schema_is_not_exposed(client):
    for url in ["/openapi.json", "/docs", "/redoc"]:
        assert client.get(url).status_code == 404, url


def test_security_headers(client):
    r = client.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "same-origin"
    assert "strict-transport-security" not in r.headers  # plain http: no HSTS


def test_hsts_only_over_https(client):
    r = client.get("https://testserver/")
    assert r.headers["strict-transport-security"] == "max-age=31536000"


def test_cross_site_changes_are_blocked(client):
    data = {"name": "Injected", "template": "no"}
    assert client.post("/raci", data=data, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert client.post("/raci", data=data, headers={"sec-fetch-site": "same-site"}).status_code == 403
    assert client.post("/raci", data=data, headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/raci", data=data, headers={"referer": "https://evil.example/page"}).status_code == 403
    ok = client.post("/raci", data=data, headers={"sec-fetch-site": "same-origin"}, follow_redirects=False)
    assert ok.status_code == 303
    ok = client.post("/raci", data=data, headers={"origin": "http://testserver"}, follow_redirects=False)
    assert ok.status_code == 303


def test_long_input_is_rejected_without_echo(client):
    r = client.post("/raci", data={"name": "A" * 500, "template": "no"})
    assert r.status_code == 422
    assert "AAAA" not in r.text and "max_length" not in r.text


def test_oversized_body_is_rejected(client):
    r = client.post("/raci", content=b"name=" + b"A" * (300 * 1024), headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 413


# ---------- UI ----------

def test_gap_table_paginates_and_filters(client):
    first = client.get("/assessments/1").text
    assert "Showing 1–25 of 78" in first and 'aria-current="page">1<' in first
    last = client.get("/assessments/1?page=4").text
    assert "Showing 76–78 of 78" in last
    assert "Showing 76–78 of 78" in client.get("/assessments/1?page=999").text  # clamps to the last page
    filtered = client.get("/assessments/1?framework=soc2&page=2").text
    assert "Showing 26–33 of 33 (filtered from 78)" in filtered
    assert "framework=soc2&amp;page=1" in filtered


def test_saving_item_returns_to_its_page(client):
    import re
    item_id = re.search(r'id="item-(\d+)"', client.get("/assessments/1?page=2").text).group(1)
    r = client.post(f"/assessments/1/items/{item_id}", data={"status": "Covered"}, follow_redirects=False)
    assert r.headers["location"] == f"/assessments/1?page=2#item-{item_id}"


def test_dashboard_dialogs_and_empty_states(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "empty.db"))
    monkeypatch.setenv("SEED_DEMO", "false")
    import app.main as main
    importlib.reload(main)
    page = TestClient(main.app).get("/").text
    assert '<dialog id="new-matrix"' in page and '<dialog id="new-assessment"' in page
    assert "Start with the AI lifecycle template" in page
    assert 'type="radio" name="template" value="yes" checked' in page


def test_static_assets_are_versioned_and_cached(client):
    import re
    page = client.get("/").text
    css = re.search(r'href="(/static/style\.css\?v=[0-9a-f]{10})"', page)
    assert css and re.search(r'src="/static/app\.js\?v=[0-9a-f]{10}"', page)
    assert client.get(css.group(1)).headers["cache-control"] == "public, max-age=31536000, immutable"
    assert client.get("/static/style.css").headers["cache-control"] == "no-cache"
