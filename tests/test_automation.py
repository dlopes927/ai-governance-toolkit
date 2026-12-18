import importlib
import io
import re
import time
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import extract, library, matcher, seed_data

SAMPLE = (Path(__file__).parent.parent / "docs/sample-policies/example-ai-acceptable-use-policy.md").read_text()
ALL_REQS = [matcher.Requirement(r[0], r[2], "x") for r in seed_data.ISO_42001 + seed_data.SOC2_CC]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("SEED_DEMO", "true")
    for var in ("READ_ONLY", "AUTOMATION", "OLLAMA_URL", "CF_ACCESS_TEAM_DOMAIN", "CF_ACCESS_AUD"):
        monkeypatch.delenv(var, raising=False)
    import app.access, app.embed, app.main as main
    importlib.reload(app.access)
    importlib.reload(app.embed)
    importlib.reload(main)
    return TestClient(main.app)


def make_docx(paragraphs: list[tuple[str, str]]) -> bytes:
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body = "".join(
        f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>' if style
        else f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
        for style, text in paragraphs
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", f"<w:document {ns}><w:body>{body}</w:body></w:document>")
    return buf.getvalue()


def make_pdf(lines: list[str]) -> bytes:
    stream = "BT /F1 11 Tf 50 750 Td 14 TL " + " ".join(f"({l}) Tj T*" for l in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return out.encode()


# ---------- library ----------

def test_library_covers_every_requirement():
    refs = {r[0] for r in seed_data.ISO_42001 + seed_data.SOC2_CC}
    assert set(library.LIBRARY) == refs
    assert all(e.elements for e in library.LIBRARY.values())


# ---------- extraction ----------

def test_extract_text_markdown_docx_and_pdf():
    assert "direction" in extract.extract_text("p.md", SAMPLE.encode())
    docx = extract.extract_text("p.docx", make_docx([("Heading1", "Incidents"), ("", "Harmful AI outputs are incidents and are escalated.")]))
    assert "# Incidents" in docx and "Harmful AI outputs" in docx
    pdf = extract.extract_text("p.pdf", make_pdf(["AI Acceptable Use Policy", "Staff must not paste confidential data into AI tools."]))
    assert "confidential data" in pdf


def test_extract_rejects_bad_files():
    for name, data, msg in [
        ("p.exe", b"x" * 100, "Upload a PDF"),
        ("p.pdf", b"not a pdf at all" * 10, "couldn't be read"),
        ("p.docx", b"PK not a zip" * 10, "couldn't be read"),
        ("p.txt", b"", "empty"),
        ("p.txt", b"short", "No readable text"),
        ("p.txt", b"x" * (extract.MAX_UPLOAD_BYTES + 1), "larger than 5 MB"),
    ]:
        with pytest.raises(extract.ExtractError, match=msg):
            extract.extract_text(name, data)


def test_docx_entity_expansion_is_refused():
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    bomb = f'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;">]><w:document {ns}><w:body><w:p><w:r><w:t>&b;</w:t></w:r></w:p></w:body></w:document>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", bomb)
    with pytest.raises(extract.ExtractError):
        extract.extract_text("p.docx", buf.getvalue())


# ---------- matching ----------

def by_ref(results):
    return {r["ref"]: r for r in results}


def test_matcher_finds_covered_partial_and_gap():
    results, info = matcher.analyze(SAMPLE, "AI Acceptable Use Policy", ALL_REQS)
    r = by_ref(results)
    assert info["ai_focused"] and info["method"] == "words"
    assert r["A.2.2"]["status"] == "Covered" and r["A.2.2"]["policy_section"] == "1. Purpose"
    assert r["A.6.2.4"]["status"] == "Covered"
    assert r["Clause 10"]["status"] == "Gap" and r["Clause 10"]["severity"] == "Significant"
    assert r["A.8.4"]["status"] == "Partial"
    assert "communicated" in r["A.8.4"]["gap_description"]
    # Quotes are copied from the policy, never generated.
    for res in results:
        for el in res["evidence"]["elements"]:
            if el["found"]:
                assert el["quote"].rstrip("…") in SAMPLE.replace("\n", " ") or el["quote"].rstrip("…")[:60] in SAMPLE


def test_optional_wording_downgrades_to_partial():
    text = "# AI risk\nWhere possible, teams should consider a risk assessment of AI systems, including bias, drift and hallucination risks, and keep a risk register."
    r = by_ref(matcher.analyze(text, "AI policy", ALL_REQS)[0])
    assert r["CC3.2"]["status"] == "Partial"
    assert "optional" in r["CC3.2"]["gap_description"]


def test_security_policy_without_ai_is_partial_not_covered():
    text = ("# Information Security Policy\n## 8. Incident management\nSecurity incidents are reported to the service desk "
            "and escalated to the security manager. The incident response plan defines roles, containment and notification steps.")
    r = by_ref(matcher.analyze(text, "Information Security Policy", ALL_REQS)[0])
    assert r["CC7.4"]["status"] == "Partial"
    assert "never mentions AI" in r["CC7.4"]["gap_description"]


def test_missing_foundational_control_is_critical():
    r = by_ref(matcher.analyze("# Travel\nStaff book travel through the portal and keep receipts for expenses.", "Travel policy", ALL_REQS)[0])
    assert r["A.2.2"]["status"] == "Gap" and r["A.2.2"]["severity"] == "Critical"
    assert r["A.2.2"]["confidence"] == "High"
    assert r["A.2.2"]["remediation_action"].startswith("Add a section for A.2.2")


def test_embeddings_are_blended_when_available():
    calls = []

    def fake_embed(texts, query):
        calls.append(query)
        return [[1.0, 0.0] for _ in texts]

    results, info = matcher.analyze(SAMPLE, "AI policy", ALL_REQS[:3], embed=fake_embed)
    assert info["method"] == "words + meaning" and calls == [False, True]
    assert results[0]["evidence"]["passages"][0]["similarity"] == 1.0


def test_matching_is_fast():
    start = time.perf_counter()
    matcher.analyze(SAMPLE * 10, "AI policy", ALL_REQS)
    assert time.perf_counter() - start < 3


# ---------- review flow ----------

def new_assessment(client) -> int:
    r = client.post("/assessments", data={"name": "Upload test", "frameworks": ["iso42001", "soc2"]}, follow_redirects=False)
    return int(r.headers["location"].rsplit("/", 1)[1])


def test_paste_review_accept_dismiss_undo(client):
    assert "Upload or paste a policy" in client.get("/").text
    aid = new_assessment(client)
    page = client.get(f"/assessments/{aid}").text
    assert 'data-open="analyze-policy"' in page and 'enctype="multipart/form-data"' in page
    r = client.post(f"/assessments/{aid}/reviews", data={"title": "AI AUP", "source": "paste", "text": SAMPLE}, follow_redirects=False)
    assert r.status_code == 303
    url = r.headers["location"]
    html = client.get(url).text
    assert "Likely covered" in html and "Checklist:" in html and "1. Purpose" in html

    ids = dict(re.findall(r'id="s-(\d+)".*?<span class="ref">([^<]+)</span>', html, re.S))
    sid = {v: k for k, v in ids.items()}
    # Accept a gap: it lands in the gap analysis and the backlog.
    assert client.post(f"{url}/suggestions/{sid['Clause 10']}/accept", follow_redirects=False).status_code == 303
    backlog = client.get(f"/assessments/{aid}/backlog").text
    assert "Clause 10" in backlog and "Add a section for Clause 10" in backlog
    # Undo puts the item back the way it was.
    client.post(f"{url}/suggestions/{sid['Clause 10']}/undo")
    assert "Clause 10" not in client.get(f"/assessments/{aid}/backlog").text
    # Dismiss leaves the gap analysis alone.
    client.post(f"{url}/suggestions/{sid['A.2.3']}/dismiss")
    assert "Dismissed" in client.get(url).text
    # Accept and edit goes to the item page.
    r = client.post(f"{url}/suggestions/{sid['A.8.4']}/accept", data={"then": "edit"}, follow_redirects=False)
    assert "/items/" in r.headers["location"]
    # Accept all high-confidence suggestions.
    client.post(f"{url}/accept-confident")
    page = client.get(f"/assessments/{aid}").text
    assert "Policy reviews" in page and "waiting for you" in page
    assert client.get(f"/assessments/{aid}?status=Covered").text.count('class="pill st-covered"') >= 3


def test_file_upload_review(client):
    aid = new_assessment(client)
    docx = make_docx([("Title", "AI Policy"), ("Heading1", "Incidents"),
                      ("", "Harmful or wrong AI outputs are treated as incidents and escalated to the AI committee, which informs affected customers.")])
    r = client.post(f"/assessments/{aid}/reviews", data={"source": "file"},
                    files={"file": ("ai-policy.docx", docx, "application/octet-stream")}, follow_redirects=False)
    assert r.status_code == 303
    html = client.get(r.headers["location"]).text
    assert "ai-policy" in html and "Uploaded ai-policy.docx" in html and "Incidents" in html


def test_upload_errors_are_friendly(client):
    aid = new_assessment(client)
    r = client.post(f"/assessments/{aid}/reviews", data={"source": "file"}, files={"file": ("x.exe", b"MZ" * 50, "application/octet-stream")})
    assert r.status_code == 400 and "Upload a PDF" in r.text
    r = client.post(f"/assessments/{aid}/reviews", data={"source": "paste", "text": ""})
    assert r.status_code == 400 and "Choose a file or paste" in r.text


def test_upload_size_limit(client):
    aid = new_assessment(client)
    r = client.post(f"/assessments/{aid}/reviews", content=b"x", headers={"content-length": str(8 * 1024 * 1024),
                                                                            "content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 413
    # Other routes keep the small limit.
    r = client.post(f"/assessments/{aid}/items/1", content=b"x", headers={"content-length": str(1024 * 1024)})
    assert r.status_code == 413


def test_automation_is_off_in_read_only_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "ro.db"))
    monkeypatch.setenv("SEED_DEMO", "true")
    monkeypatch.setenv("READ_ONLY", "true")
    import app.main as main
    importlib.reload(main)
    c = TestClient(main.app)
    assert "analyze-policy" not in c.get("/assessments/1").text
    assert "Upload or paste" not in c.get("/").text
    assert c.get("/assessments/1/reviews/1").status_code == 404
    assert c.post("/assessments/1/reviews", data={"source": "paste", "text": SAMPLE}).status_code == 403


def test_automation_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "off.db"))
    monkeypatch.setenv("SEED_DEMO", "true")
    monkeypatch.delenv("READ_ONLY", raising=False)
    monkeypatch.setenv("AUTOMATION", "false")
    import app.main as main
    importlib.reload(main)
    c = TestClient(main.app)
    assert "analyze-policy" not in c.get("/assessments/1").text
    assert c.post("/assessments/1/reviews", data={"source": "paste", "text": SAMPLE}).status_code == 404


# ---------- Cloudflare Access check ----------

def test_cloudflare_access_token_is_required_when_configured(tmp_path, monkeypatch):
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "cf.db"))
    monkeypatch.delenv("READ_ONLY", raising=False)
    monkeypatch.setenv("CF_ACCESS_TEAM_DOMAIN", "example.cloudflareaccess.com")
    monkeypatch.setenv("CF_ACCESS_AUD", "aud-123")
    import app.access as access, app.main as main
    importlib.reload(access)
    importlib.reload(main)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class FakeJwks:
        def get_signing_key_from_jwt(self, token):
            return type("K", (), {"key": key.public_key()})()

    monkeypatch.setattr(access, "_client", FakeJwks())
    c = TestClient(main.app)
    now = int(time.time())

    def token(aud="aud-123", iss="https://example.cloudflareaccess.com", exp=now + 300):
        return jwt.encode({"aud": aud, "iss": iss, "iat": now, "exp": exp, "email": "a@example.com"}, key, algorithm="RS256")

    assert c.get("/healthz").status_code == 200  # local health checks still work
    assert c.get("/").status_code == 403
    assert c.get("/", headers={"Cf-Access-Jwt-Assertion": "garbage"}).status_code == 403
    assert c.get("/", headers={"Cf-Access-Jwt-Assertion": token(aud="other")}).status_code == 403
    assert c.get("/", headers={"Cf-Access-Jwt-Assertion": token(iss="https://evil.example")}).status_code == 403
    assert c.get("/", headers={"Cf-Access-Jwt-Assertion": token(exp=now - 60)}).status_code == 403
    assert c.get("/", headers={"Cf-Access-Jwt-Assertion": token()}).status_code == 200
    monkeypatch.delenv("CF_ACCESS_TEAM_DOMAIN")
    monkeypatch.delenv("CF_ACCESS_AUD")
    importlib.reload(access)
