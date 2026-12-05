"""Connects the web app to the pipeline: store documents safely, process them, save results, re-check after edits."""
from __future__ import annotations

import base64
import hashlib
import os
import tempfile
from datetime import date
from pathlib import Path

from cryptography.fernet import Fernet
from sqlalchemy import select

from app.anomaly import History
from app.models import Invoice
from app.pipeline import Outcome, check_invoice, process
from app.validation.uae_checks import _name_key
from app.web.db import (AnomalyRow, AuditLog, Business, Document, ExtractedField, InvoiceRow, Partner, SessionLocal,
                        ValidationResult, XmlExport)

_KEY = os.environ.get("MUTABIQ_FILE_KEY") or base64.urlsafe_b64encode(
    hashlib.sha256(os.environ.get("SECRET_KEY", "mutabiq-dev-secret").encode()).digest()).decode()
FERNET = Fernet(_KEY)
LLM = os.environ.get("MUTABIQ_LLM", "gemini" if os.environ.get("GEMINI_API_KEY") else "tesseract")


def encrypt(data: bytes) -> bytes:
    return FERNET.encrypt(data)


def decrypt(data: bytes) -> bytes:
    return FERNET.decrypt(data)


def audit(db, business_id, user_id, entity, entity_id, action, detail=""):
    db.add(AuditLog(business_id=business_id, user_id=user_id, entity=entity, entity_id=entity_id, action=action, detail=detail))


def partners_map(db, business_id) -> dict:
    return {p.name_key: p.trn for p in db.scalars(select(Partner).where(Partner.business_id == business_id)) if p.trn}


def history_for(db, business_id, exclude_id=None) -> History:
    h = History()
    rows = db.scalars(select(InvoiceRow).where(InvoiceRow.business_id == business_id, InvoiceRow.status != "rejected")
                      .order_by(InvoiceRow.created_at, InvoiceRow.id))
    for r in rows:
        if r.id != exclude_id:
            h.add(f"invoice #{r.id} ({r.invoice_number})", Invoice(**r.data))
    return h


def _save_outcome(db, row: InvoiceRow, out_invoice: Invoice, xml: bytes, official, uae, anomalies):
    row.data = out_invoice.model_dump(mode="json")
    row.invoice_number = out_invoice.number
    row.type_code = out_invoice.type_code
    row.issue_date = out_invoice.issue_date.isoformat()
    row.buyer_name = out_invoice.buyer.legal_name
    row.total_incl_vat = float(out_invoice.stated_total_incl_vat or out_invoice.total_incl_vat)
    row.results.clear()
    row.anomalies.clear()
    for r in official:
        row.results.append(ValidationResult(source="official", rule_id=r.rule_id, severity=r.severity, message=r.message))
    for r in uae:
        row.results.append(ValidationResult(source="uae", rule_id=r.check_id, severity=r.severity, field=r.field, message=r.message))
    for a in anomalies:
        row.anomalies.append(AnomalyRow(type=a.kind, score=a.score, message=a.message))
    fatal = any(r.severity == "fatal" for r in official) or any(r.severity == "fatal" for r in uae)
    return fatal, xml


def process_document(document_id: int):
    """Runs in the background after upload."""
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        biz = db.get(Business, doc.business_id)
        doc.status = "processing"
        db.commit()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / doc.filename
            path.write_bytes(decrypt(doc.content_encrypted))
            out: Outcome = process(path, biz.profile(), partners_map(db, biz.id), history_for(db, biz.id), llm=LLM)
        row = InvoiceRow(business_id=biz.id, document_id=doc.id, invoice_number="", type_code="380", issue_date="",
                         buyer_name="", total_incl_vat=0, status="needs_review", data={}, extractor=out.extractor)
        db.add(row)
        db.flush()
        _save_outcome(db, row, out.invoice, out.xml, out.official, out.uae, out.anomalies)
        for k, v in (out.raw or {}).items():
            if k in ("lines", "confidence") or k.startswith("_"):
                continue
            c = (out.confidence or {}).get(k, 1.0)
            row.fields.append(ExtractedField(field_name=k, extracted_value="" if v is None else str(v), confidence=c,
                                             final_value="" if v is None else str(v)))
        row.status = out.status
        if row.status == "approved":
            db.add(XmlExport(invoice_id=row.id, xml=out.xml.decode()))
        doc.status = "done"
        db.flush()
        audit(db, biz.id, None, "invoice", row.id, "processed",
              f"{out.extractor}; status {row.status}; filled from profile: {', '.join(out.filled_from_profile) or 'nothing'}")
        if row.status == "approved":
            _remember_partner(db, biz.id, out.invoice)
        db.commit()
    except Exception as e:
        db.rollback()
        doc = db.get(Document, document_id)
        doc.status, doc.error = "failed", f"{type(e).__name__}: {e}"[:500]
        db.commit()
    finally:
        db.close()
        from app.web import answer_cache
        answer_cache.save()


def _remember_partner(db, business_id, inv: Invoice):
    key = _name_key(inv.buyer.legal_name)
    if not key or not inv.buyer.trn:
        return
    p = db.scalar(select(Partner).where(Partner.business_id == business_id, Partner.name_key == key))
    if not p:
        db.add(Partner(business_id=business_id, name_key=key, legal_name=inv.buyer.legal_name, trn=inv.buyer.trn))
    elif not p.trn:
        p.trn = inv.buyer.trn


def recheck(db, row: InvoiceRow, inv: Invoice):
    biz = db.get(Business, row.business_id)
    xml, official, uae, anomalies, _ = check_invoice(inv, biz.profile(), partners_map(db, biz.id),
                                                     history_for(db, biz.id, exclude_id=row.id), date.today())
    fatal, xml = _save_outcome(db, row, inv, xml, official, uae, anomalies)
    return fatal, xml


def approve(db, row: InvoiceRow, user_id: int) -> bool:
    fatal, xml = recheck(db, row, Invoice(**row.data))
    if fatal:
        return False
    row.status = "approved"
    for a in row.anomalies:
        a.resolved = True
    db.add(XmlExport(invoice_id=row.id, xml=xml.decode()))
    _remember_partner(db, row.business_id, Invoice(**row.data))
    audit(db, row.business_id, user_id, "invoice", row.id, "approved")
    return True


def latest_xml(db, invoice_id: int):
    return db.scalar(select(XmlExport).where(XmlExport.invoice_id == invoice_id).order_by(XmlExport.id.desc()))
