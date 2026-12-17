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
    page = client.get(f"/assessments/{aid}").text
    assert "A.10.4</a>" in page and "CC6.8</a>" not in page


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
