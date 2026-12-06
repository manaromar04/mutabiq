"""Mutabiq web application (FastAPI + server-rendered pages).

Run locally:  uvicorn app.web.main:app --reload
"""
from __future__ import annotations

import hashlib
import hmac
import io
import os
import re
import time
import zipfile
from collections import Counter
from decimal import Decimal
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from starlette.middleware.sessions import SessionMiddleware

from app.extraction.normalise import norm_amount, norm_date, norm_qty, norm_text, norm_trn
from app.models import Invoice, InvoiceLine
from app.web import service
from app.web.db import (AuditLog, Business, Correction, Document, InvoiceRow, Partner, SessionLocal, User,
                        ValidationResult, init_db)
from app.web.i18n import t

HERE = Path(__file__).parent
ALLOWED = {".pdf", ".jpg", ".jpeg", ".png", ".xlsx"}
MAX_BYTES = 10 * 1024 * 1024

app = FastAPI(title="Mutabiq")
app.add_middleware(SessionMiddleware, secret_key=os.environ.get("SECRET_KEY", "mutabiq-dev-secret"),
                   https_only=bool(os.environ.get("RENDER")),   # secure cookie when served over HTTPS
                   same_site="lax", max_age=8 * 3600)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")


# ------------------------------------------------------------------ security
def hash_password(pw: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)
    return f"pbkdf2${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    _, salt, h = stored.split("$")
    return hmac.compare_digest(hash_password(pw, bytes.fromhex(salt)).split("$")[2], h)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class LoginRequired(Exception):
    pass


@app.exception_handler(LoginRequired)
def _login_redirect(request, exc):
    return RedirectResponse("/login", status_code=303)


def current_user(request: Request, db=Depends(get_db)) -> User:
    uid = request.session.get("uid")
    user = db.get(User, uid) if uid else None
    if not user:
        raise LoginRequired()
    return user


def require(*roles):
    def dep(user: User = Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403, "Your role cannot do this.")
        return user
    return dep


def own_invoice(db, user, invoice_id) -> InvoiceRow:
    row = db.get(InvoiceRow, invoice_id)
    if not row or row.business_id != user.business_id:      # one business never sees another's data
        raise HTTPException(404)
    return row


def render(request, name, user=None, **ctx):
    lang = request.session.get("lang", "en")
    return templates.TemplateResponse(request, name, {"user": user, "lang": lang, "t": lambda k: t(k, lang), **ctx})


@app.on_event("startup")
def startup():
    init_db()
    from app.web.seed import ensure_products, seed_if_empty
    seed_if_empty()
    if os.environ.get("MUTABIQ_DEMO", "1") == "1":
        ensure_products()
    from app.web import answer_cache
    answer_cache.restore()
    answer_cache.warm_samples()
    from evaluation.remote_run import start_if_requested
    start_if_requested()


# ------------------------------------------------------------------ auth
@app.get("/health")
def health():
    return {"ok": True}


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return render(request, "login.html", demo=os.environ.get("MUTABIQ_DEMO", "1") == "1")


FAILED: dict[str, list[float]] = {}   # email -> times of recent failed logins
MAX_FAILS, LOCK_SECONDS = 5, 300


@app.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...), db=Depends(get_db)):
    email = email.strip().lower()
    now_t = time.time()
    recent = [x for x in FAILED.get(email, []) if now_t - x < LOCK_SECONDS]
    if len(recent) >= MAX_FAILS:
        return render(request, "login.html", error="Too many failed attempts. Try again in 5 minutes.", demo=True)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not check_password(password, user.password_hash):
        FAILED[email] = recent + [now_t]
        return render(request, "login.html", error="Wrong email or password.", demo=True)
    FAILED.pop(email, None)
    request.session["uid"] = user.id
    service.audit(db, user.business_id, user.id, "user", user.id, "login")
    db.commit()
    return RedirectResponse("/", status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/lang/{code}")
def set_lang(code: str, request: Request):
    request.session["lang"] = "ar" if code == "ar" else "en"
    return RedirectResponse(request.headers.get("referer") or "/", status_code=303)


# ------------------------------------------------------------------ dashboard + upload
def stats(db, business_id):
    rows = db.execute(select(InvoiceRow.status, func.count()).where(InvoiceRow.business_id == business_id)
                      .group_by(InvoiceRow.status)).all()
    c = dict(rows)
    processing = db.scalar(select(func.count()).select_from(Document).where(
        Document.business_id == business_id, Document.status.in_(["queued", "processing"])))
    failed = db.scalar(select(func.count()).select_from(Document).where(Document.business_id == business_id, Document.status == "failed"))
    total = sum(c.values())
    return {"total": total, "approved": c.get("approved", 0), "needs_review": c.get("needs_review", 0),
            "rejected": c.get("rejected", 0), "processing": processing, "failed": failed,
            "score": round(100 * c.get("approved", 0) / total) if total else 0}


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, status: str = "", q: str = "", user: User = Depends(current_user), db=Depends(get_db)):
    query = select(InvoiceRow).where(InvoiceRow.business_id == user.business_id)
    if status:
        query = query.where(InvoiceRow.status == status)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.where(InvoiceRow.invoice_number.ilike(like) | InvoiceRow.buyer_name.ilike(like) | InvoiceRow.issue_date.like(like))
    invoices = db.scalars(query.order_by(InvoiceRow.id.desc()).limit(300)).all()
    pending = db.scalars(select(Document).where(Document.business_id == user.business_id,
                                                Document.status.in_(["queued", "processing", "failed"]))
                         .order_by(Document.id.desc()).limit(20)).all()
    flags = {r.id: (sum(1 for v in r.results if v.severity == "fatal"), len(r.anomalies)) for r in invoices}
    from app.web.seed import SAMPLES
    return render(request, "dashboard.html", user, invoices=invoices, stats=stats(db, user.business_id),
                  status=status, q=q, pending=pending, flags=flags, biz=db.get(Business, user.business_id), samples=SAMPLES,
                  extractor=service.LLM)


@app.post("/upload")
async def upload(background: BackgroundTasks, files: list[UploadFile] = File(...),
                 user: User = Depends(require("owner", "reviewer", "admin")), db=Depends(get_db)):
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        data = await f.read()
        if ext not in ALLOWED or not data or len(data) > MAX_BYTES:
            continue
        doc = Document(business_id=user.business_id, filename=Path(f.filename).name, file_type=ext.lstrip("."),
                       content_encrypted=service.encrypt(data))
        db.add(doc)
        db.flush()
        service.audit(db, user.business_id, user.id, "document", doc.id, "uploaded", doc.filename)
        background.add_task(service.process_document, doc.id)
    db.commit()
    return RedirectResponse("/", status_code=303)


@app.post("/samples/{doc_id}")
def try_sample(doc_id: str, background: BackgroundTasks, user: User = Depends(require("owner", "reviewer", "admin")), db=Depends(get_db)):
    """Demo: upload one of the prepared sample invoices with one click."""
    from app.web.seed import SAMPLES, sample_path
    if doc_id not in {s for s, _ in SAMPLES}:
        raise HTTPException(404)
    path = sample_path(doc_id)
    doc = Document(business_id=user.business_id, filename=path.name, file_type=path.suffix.lstrip("."),
                   content_encrypted=service.encrypt(path.read_bytes()))
    db.add(doc)
    db.flush()
    service.audit(db, user.business_id, user.id, "document", doc.id, "uploaded sample", doc.filename)
    db.commit()
    background.add_task(service.process_document, doc.id)
    return RedirectResponse("/", status_code=303)


@app.get("/api/status")
def api_status(user: User = Depends(current_user), db=Depends(get_db)):
    return JSONResponse(stats(db, user.business_id))


@app.get("/documents/{doc_id}/file")
def document_file(doc_id: int, user: User = Depends(current_user), db=Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc or doc.business_id != user.business_id:
        raise HTTPException(404)
    media = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
             "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[doc.file_type]
    return Response(service.decrypt(doc.content_encrypted), media_type=media,
                    headers={"Content-Disposition": f'inline; filename="{doc.filename}"'})


# ------------------------------------------------------------------ review
FIELD_OF = {"buyer.trn": "buyer_trn", "seller.trn": "seller_trn", "vat": "vat_amount", "total_incl_vat": "total_incl_vat",
            "due_date": "due_date", "issue_date": "issue_date", "original_invoice_number": "original_invoice_number",
            "seller.trade_license": "profile", "iban": "profile"}


def _sheet_html(data: bytes) -> list[list[str]]:
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(data), data_only=True).active
    return [["" if c is None else str(c) for c in row] for row in ws.iter_rows(values_only=True)]


@app.get("/invoices/{invoice_id}", response_class=HTMLResponse)
def review(invoice_id: int, request: Request, user: User = Depends(current_user), db=Depends(get_db)):
    row = own_invoice(db, user, invoice_id)
    inv = Invoice(**row.data)
    flagged: dict[str, list[str]] = {}       # errors that block approval, shown in red next to the field
    noted: dict[str, list[str]] = {}         # warnings, shown in amber
    for r in row.results:
        key = FIELD_OF.get(r.field) or (f"line{r.field.split('[')[1].split(']')[0]}" if r.field.startswith("lines[") else "")
        if key:
            (flagged if r.severity == "fatal" else noted).setdefault(key, []).append(r.message)
    conf = {f.field_name: f.confidence for f in row.fields}
    sheet = _sheet_html(service.decrypt(row.document.content_encrypted)) if row.document and row.document.file_type == "xlsx" else None
    fatal = [r for r in row.results if r.severity == "fatal"]
    warnings = [r for r in row.results if r.severity != "fatal"]
    queue = db.scalars(select(InvoiceRow.id).where(InvoiceRow.business_id == user.business_id,
                                                   InvoiceRow.status == "needs_review").order_by(InvoiceRow.id)).all()
    nxt = next((i for i in queue if i > row.id), None)
    return render(request, "review.html", user, row=row, inv=inv, flagged=flagged, noted=noted, conf=conf, sheet=sheet,
                  fatal=fatal, warnings=warnings, next_id=nxt, msg=request.query_params.get("msg", ""))


@app.post("/invoices/{invoice_id}/save")
async def save(invoice_id: int, request: Request, user: User = Depends(require("owner", "reviewer", "admin")), db=Depends(get_db)):
    row = own_invoice(db, user, invoice_id)
    form = await request.form()
    inv = Invoice(**row.data)
    before = inv.model_dump(mode="json")

    def setv(field, value):
        old = before
        for p in field.split("."):
            old = old.get(p) if isinstance(old, dict) else None
        if str(old if old is not None else "") != str(value if value is not None else ""):
            db.add(Correction(invoice_id=row.id, user_id=user.id, field_name=field, old_value=str(old or ""), new_value=str(value or "")))

    vals = {
        "number": norm_text(form.get("invoice_number")) or inv.number,
        "issue_date": norm_date(form.get("issue_date")) or inv.issue_date,
        "due_date": norm_date(form.get("due_date")),
        "original_invoice_number": norm_text(form.get("original_invoice_number")) or None,
        "stated_total_excl_vat": norm_amount(form.get("total_excl_vat")),
        "stated_vat": norm_amount(form.get("vat_amount")),
        "stated_total_incl_vat": norm_amount(form.get("total_incl_vat")),
    }
    for k, v in vals.items():
        setv(k, v.isoformat() if hasattr(v, "isoformat") else v)
        setattr(inv, k, v)
    for k, attr in (("seller_trn", "seller.trn"), ("buyer_trn", "buyer.trn"), ("buyer_name", "buyer.legal_name")):
        v = norm_trn(form.get(k)) if k.endswith("trn") else norm_text(form.get(k))
        setv(attr, v)
        setattr(inv.seller if attr.startswith("seller") else inv.buyer, attr.split(".")[1], v)
    lines = []
    for i in range(1, 51):
        if f"line_{i}_qty" not in form:
            break
        if form.get(f"line_{i}_delete"):
            continue
        q, p, n = norm_qty(form.get(f"line_{i}_qty")), norm_amount(form.get(f"line_{i}_price")), norm_amount(form.get(f"line_{i}_total"))
        old = inv.lines[i - 1] if i - 1 < len(inv.lines) else None
        line = (old.model_copy() if old else InvoiceLine(description="Item", quantity=Decimal(1), unit_price=Decimal(0)))
        line.description = norm_text(form.get(f"line_{i}_description")) or line.description
        line.quantity, line.unit_price = q or line.quantity, p if p is not None else line.unit_price
        line.stated_net = n if n is not None and n != line.net else None
        if old and (old.quantity != line.quantity or old.unit_price != line.unit_price or old.stated_net != line.stated_net):
            db.add(Correction(invoice_id=row.id, user_id=user.id, field_name=f"lines[{i}]",
                              old_value=f"{old.quantity} x {old.unit_price} = {old.stated_net or old.net}",
                              new_value=f"{line.quantity} x {line.unit_price} = {line.stated_net or line.net}"))
        lines.append(line)
    inv.lines = lines
    if inv.stated_total_excl_vat is None and inv.stated_vat is None and inv.stated_total_incl_vat is None:
        pass
    fatal, _ = service.recheck(db, row, inv)
    row.status = "needs_review"
    service.audit(db, row.business_id, user.id, "invoice", row.id, "corrected", f"{'still has errors' if fatal else 'now valid'}")
    db.commit()
    return RedirectResponse(f"/invoices/{row.id}?msg={'saved' if fatal else 'valid'}", status_code=303)


@app.post("/invoices/{invoice_id}/approve")
def approve(invoice_id: int, user: User = Depends(require("owner", "reviewer", "admin")), db=Depends(get_db)):
    row = own_invoice(db, user, invoice_id)
    ok = service.approve(db, row, user.id)
    db.commit()
    return RedirectResponse(f"/invoices/{row.id}?msg={'approved' if ok else 'blocked'}", status_code=303)


@app.post("/invoices/{invoice_id}/reject")
def reject(invoice_id: int, user: User = Depends(require("owner", "reviewer", "admin")), db=Depends(get_db)):
    row = own_invoice(db, user, invoice_id)
    row.status = "rejected"
    service.audit(db, row.business_id, user.id, "invoice", row.id, "rejected")
    db.commit()
    return RedirectResponse("/", status_code=303)


@app.post("/profile/products")
def add_product(name: str = Form(...), name_ar: str = Form(""), kind: str = Form("G"), code: str = Form(...),
                user: User = Depends(require("owner", "admin")), db=Depends(get_db)):
    from app.web.db import Product
    db.add(Product(business_id=user.business_id, name=name.strip(), name_ar=name_ar.strip(),
                   kind="S" if kind == "S" else "G", code=re.sub(r"\D", "", code)))
    service.audit(db, user.business_id, user.id, "business", user.business_id, "product added", name.strip())
    db.commit()
    return RedirectResponse("/profile", status_code=303)


@app.post("/demo/reset")
def demo_reset(user: User = Depends(require("owner", "admin")), db=Depends(get_db)):
    """Demo only: removes everything uploaded since the demo data was created, so a presentation starts clean."""
    if os.environ.get("MUTABIQ_DEMO", "1") != "1":
        raise HTTPException(404)
    from app.web.db import AuditLog, Correction, ExtractedField, XmlExport
    rows = db.scalars(select(InvoiceRow).where(InvoiceRow.business_id == user.business_id,
                                               InvoiceRow.extractor != "imported history")).all()
    for r in rows:
        for model in (Correction, XmlExport):
            for x in db.scalars(select(model).where(model.invoice_id == r.id)):
                db.delete(x)
        db.delete(r)
    db.flush()
    kept = set(db.scalars(select(InvoiceRow.document_id).where(InvoiceRow.business_id == user.business_id)))
    for d in db.scalars(select(Document).where(Document.business_id == user.business_id)):
        if d.id not in kept:
            db.delete(d)
    for a in db.scalars(select(AuditLog).where(AuditLog.business_id == user.business_id, AuditLog.action != "imported")):
        db.delete(a)
    db.commit()
    return RedirectResponse("/", status_code=303)


@app.get("/invoices/{invoice_id}/xml")
def xml(invoice_id: int, user: User = Depends(current_user), db=Depends(get_db)):
    row = own_invoice(db, user, invoice_id)
    x = service.latest_xml(db, row.id)
    if row.status != "approved" or not x:
        raise HTTPException(409, "Only approved invoices have a PINT AE file.")
    return Response(x.xml, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{row.invoice_number.replace("/", "-")}.xml"'})


@app.get("/export.zip")
def export_zip(user: User = Depends(current_user), db=Depends(get_db)):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for row in db.scalars(select(InvoiceRow).where(InvoiceRow.business_id == user.business_id, InvoiceRow.status == "approved")):
            x = service.latest_xml(db, row.id)
            if x:
                z.writestr(f"{row.invoice_number.replace('/', '-')}_{row.id}.xml", x.xml)
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="mutabiq_pint_ae.zip"'})


# ------------------------------------------------------------------ readiness, partners, profile, audit
@app.get("/readiness", response_class=HTMLResponse)
def readiness(request: Request, user: User = Depends(current_user), db=Depends(get_db)):
    s = stats(db, user.business_id)
    res = db.execute(select(ValidationResult.rule_id, ValidationResult.message, ValidationResult.source)
                     .join(InvoiceRow, InvoiceRow.id == ValidationResult.invoice_id)
                     .where(InvoiceRow.business_id == user.business_id, ValidationResult.severity == "fatal")).all()
    counts = Counter(r[0] for r in res)
    example = {r[0]: r[1] for r in res}
    top = [(k, n, example[k]) for k, n in counts.most_common(8)]
    anomalies = Counter(a.type for r in db.scalars(select(InvoiceRow).where(InvoiceRow.business_id == user.business_id)) for a in r.anomalies)
    fixed = db.scalar(select(func.count()).select_from(Correction).join(InvoiceRow, InvoiceRow.id == Correction.invoice_id)
                      .where(InvoiceRow.business_id == user.business_id))
    return render(request, "readiness.html", user, s=s, top=top, anomalies=anomalies, fixed=fixed, biz=db.get(Business, user.business_id))


@app.get("/partners", response_class=HTMLResponse)
def partners(request: Request, user: User = Depends(current_user), db=Depends(get_db)):
    rows = db.scalars(select(Partner).where(Partner.business_id == user.business_id).order_by(Partner.legal_name)).all()
    return render(request, "partners.html", user, partners=rows)


@app.get("/profile", response_class=HTMLResponse)
def profile(request: Request, user: User = Depends(current_user), db=Depends(get_db)):
    return render(request, "profile.html", user, biz=db.get(Business, user.business_id), msg=request.query_params.get("msg", ""))


@app.post("/profile")
def profile_save(legal_name: str = Form(...), legal_name_ar: str = Form(""), trn: str = Form(...), trade_license: str = Form(""),
                 iban: str = Form(""), emirate: str = Form("DXB"), default_payment_terms: str = Form("Due on receipt"),
                 street: str = Form(""), city: str = Form(""),
                 user: User = Depends(require("owner", "admin")), db=Depends(get_db)):
    b = db.get(Business, user.business_id)
    b.legal_name, b.legal_name_ar, b.trn, b.trade_license = legal_name, legal_name_ar, norm_trn(trn) or b.trn, trade_license
    b.iban, b.emirate, b.default_payment_terms = iban.replace(" ", ""), emirate, default_payment_terms
    b.street, b.city = street, city
    service.audit(db, b.id, user.id, "business", b.id, "profile updated")
    db.commit()
    return RedirectResponse("/profile?msg=saved", status_code=303)


@app.get("/audit", response_class=HTMLResponse)
def audit_page(request: Request, user: User = Depends(require("owner", "admin")), db=Depends(get_db)):
    rows = db.scalars(select(AuditLog).where(AuditLog.business_id == user.business_id).order_by(AuditLog.id.desc()).limit(200)).all()
    names = {u.id: u.name for u in db.scalars(select(User).where(User.business_id == user.business_id))}
    return render(request, "audit.html", user, rows=rows, names=names)
