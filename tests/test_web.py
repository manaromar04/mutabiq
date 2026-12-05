"""End-to-end tests of the web app: authentication, authorisation, upload, review, export (Chapter 6, test cases TC-W*).

Runs against a throw-away SQLite database. Background processing runs inline in the TestClient.
"""
import os
import re
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["MUTABIQ_DEMO_SELLER"] = "Najm Al Sharq Office Supplies Trading"
os.environ["MUTABIQ_LLM"] = "tesseract"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.web import main  # noqa: E402
from app.web.db import Business, Document, InvoiceRow, SessionLocal, User  # noqa: E402

PW = "Mutabiq-2026"


@pytest.fixture(scope="module")
def app_client():
    with TestClient(main.app) as c:
        yield c


def login(c, email="owner@mutabiq.demo", pw=PW):
    c.cookies.clear()
    return c.post("/login", data={"email": email, "password": pw}, follow_redirects=False)


def upload_sample(c, doc_id):
    raw = open(f"data/synthetic/documents/{doc_id}.xlsx", "rb").read()
    c.post("/upload", files=[("files", (f"{doc_id}.xlsx", raw))], follow_redirects=False)
    with SessionLocal() as db:
        row = db.scalars(select(InvoiceRow).order_by(InvoiceRow.id.desc())).first()
        row.n_anomalies = len(row.anomalies)
        return row


def test_pages_need_login(app_client):
    app_client.cookies.clear()
    for path in ["/", "/readiness", "/audit", "/invoices/1", "/export.zip"]:
        r = app_client.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"


def test_wrong_password_rejected(app_client):
    r = login(app_client, pw="wrong")
    assert r.status_code == 200 and "Wrong email or password" in r.text


def test_lockout_after_five_failures(app_client):
    email = "reviewer@mutabiq.demo"
    for _ in range(5):
        login(app_client, email, "wrong")
    r = login(app_client, email, PW)            # even the right password is refused while locked
    assert "Too many failed attempts" in r.text
    main.FAILED.pop(email, None)


def test_passwords_are_hashed():
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "owner@mutabiq.demo"))
    assert PW not in u.password_hash and u.password_hash.startswith("pbkdf2$")


def test_reviewer_cannot_change_profile_or_read_audit(app_client):
    assert login(app_client, "reviewer@mutabiq.demo").status_code == 303
    assert app_client.get("/audit").status_code == 403
    assert app_client.post("/profile", data={"trn": "100000000000003"}).status_code == 403


def test_other_business_cannot_see_invoice(app_client):
    login(app_client)
    row = upload_sample(app_client, "doc_0280")
    with SessionLocal() as db:
        other = Business(legal_name="Other Co", trn="100000000000103")
        db.add(other)
        db.flush()
        db.add(User(business_id=other.id, email="other@test.local", name="Other", role="owner",
                    password_hash=main.hash_password(PW)))
        db.commit()
    login(app_client, "other@test.local")
    assert app_client.get(f"/invoices/{row.id}").status_code == 404
    assert app_client.get(f"/invoices/{row.id}/xml").status_code == 404


def test_upload_stores_file_encrypted_and_rejects_other_types(app_client):
    login(app_client)
    raw = open("data/synthetic/documents/doc_0283.xlsx", "rb").read()
    app_client.post("/upload", files=[("files", ("a.xlsx", raw)), ("files", ("evil.exe", b"MZ..."))], follow_redirects=False)
    with SessionLocal() as db:
        docs = db.scalars(select(Document).order_by(Document.id.desc()).limit(2)).all()
    assert all(d.filename != "evil.exe" for d in docs)
    assert docs[0].filename == "a.xlsx" and raw[:50] not in docs[0].content_encrypted


def test_clean_invoice_is_approved_and_exports_xml(app_client):
    login(app_client)
    row = upload_sample(app_client, "doc_0298")     # the one clean Excel invoice not already in the demo history
    assert row.status == "approved"
    r = app_client.get(f"/invoices/{row.id}/xml")
    assert r.status_code == 200 and b"urn:peppol:pint:billing-1@ae-1" in r.content


def test_invoice_with_errors_cannot_be_approved_or_exported(app_client):
    login(app_client)
    row = upload_sample(app_client, "doc_0300")          # due date before issue date
    assert row.status == "needs_review"
    app_client.post(f"/invoices/{row.id}/approve", follow_redirects=False)
    with SessionLocal() as db:
        assert db.get(InvoiceRow, row.id).status == "needs_review"
    assert app_client.get(f"/invoices/{row.id}/xml").status_code == 409


def test_correction_revalidates_and_is_logged(app_client):
    login(app_client)
    row = upload_sample(app_client, "doc_0300")
    page = app_client.get(f"/invoices/{row.id}").text
    form = dict(re.findall(r'name="([a-z_0-9]+)" value="([^"]*)"', page))
    form["due_date"] = "2026-09-08"
    r = app_client.post(f"/invoices/{row.id}/save", data=form, follow_redirects=False)
    assert "msg=valid" in r.headers["location"]
    app_client.post(f"/invoices/{row.id}/approve")
    with SessionLocal() as db:
        assert db.get(InvoiceRow, row.id).status == "approved"
    audit = app_client.get("/audit").text
    assert "corrected" in audit and "approved" in audit


def test_duplicate_upload_is_flagged(app_client):
    login(app_client)
    row = upload_sample(app_client, "doc_0297")     # already in the demo history
    assert row.status == "needs_review" and row.n_anomalies


def test_search_is_safe_and_filters(app_client):
    login(app_client)
    assert "INV0298" in app_client.get("/?q=INV0298").text
    r = app_client.get("/", params={"q": "' OR 1=1 --"})
    assert r.status_code == 200 and "INV0298" not in r.text


def test_demo_reset_removes_uploads_but_keeps_history(app_client):
    login(app_client)
    with SessionLocal() as db:
        history = db.scalar(select(func.count()).select_from(InvoiceRow).where(InvoiceRow.extractor == "imported history"))
    upload_sample(app_client, "doc_0283")
    app_client.post("/demo/reset", follow_redirects=False)
    with SessionLocal() as db:
        biz = db.scalar(select(User).where(User.email == "owner@mutabiq.demo")).business_id
        left = db.scalars(select(InvoiceRow).where(InvoiceRow.business_id == biz)).all()
    assert len(left) == history and all(r.extractor == "imported history" for r in left)
