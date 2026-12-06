"""Demo data: one SME from the synthetic dataset, its history, and sample invoices to try.

The demo business is "Silver Dune Building Materials Trading" (bilingual invoices).
Its clean past invoices are imported as history, so duplicate and unusual-amount
detection have something to compare against. Seven of its documents are kept
back as samples the examiner can run live, each showing a different problem.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from sqlalchemy import select

from app.mapping.ubl import to_ubl
from app.models import Invoice
from app.profile import apply_profile
from app.web import service
from app.web.db import Business, Document, InvoiceRow, Partner, SessionLocal, User, XmlExport

DATA = Path(__file__).resolve().parents[2] / "data" / "synthetic"
DEMO_SELLER = os.environ.get("MUTABIQ_DEMO_SELLER", "Silver Dune Building Materials Trading")
SPREADSHEET_SAMPLES = [
    ("doc_0298", "Clean Excel invoice"),
    ("doc_0290", "Credit note (Excel)"),
    ("doc_0280", "Total does not add up (Excel)"),
    ("doc_0283", "Customer TRN missing (Excel)"),
    ("doc_0300", "Due date before issue date (Excel)"),
]
SAMPLES = SPREADSHEET_SAMPLES if DEMO_SELLER.startswith("Najm") else [  # (doc id, what it demonstrates)
    ("doc_0149", "Clean bilingual invoice (PDF)"),
    ("doc_0134", "Buyer TRN in the wrong format (PDF)"),
    ("doc_0135", "Total does not add up (scanned)"),
    ("doc_0147", "Due date before issue date (scanned)"),
    ("doc_0143", "Unusually large quantity (PDF)"),
    ("doc_0310", "Duplicate upload of an earlier invoice (scanned)"),
    ("doc_0144", "Tax credit note (PDF)"),
]


def _gt(doc_id):
    return json.loads((DATA / "ground_truth" / f"{doc_id}.json").read_text(encoding="utf-8"))


def seed_if_empty():
    db = SessionLocal()
    try:
        if db.scalar(select(User).limit(1)):
            return
        from app.web.main import hash_password
        profiles = json.loads((DATA / "seller_profiles.json").read_text(encoding="utf-8"))
        prof = next(p for p in profiles.values() if p["legal_name_en"] == DEMO_SELLER)
        biz = Business(legal_name=prof["legal_name_en"], legal_name_ar=prof["legal_name_ar"], trn=prof["trn"],
                       trade_license=prof["trade_license"], iban=prof["iban"], emirate=prof["emirate"],
                       default_payment_terms=prof["default_payment_terms"], street=prof.get("street", ""), city=prof.get("city", ""))
        db.add(biz)
        db.flush()
        pw = hash_password(os.environ.get("MUTABIQ_DEMO_PASSWORD", "Mutabiq-2026"))
        db.add_all([User(business_id=biz.id, email="owner@mutabiq.demo", name="Demo Owner", password_hash=pw, role="owner"),
                    User(business_id=biz.id, email="reviewer@mutabiq.demo", name="Demo Accountant", password_hash=pw, role="reviewer")])
        sample_ids = {s for s, _ in SAMPLES}
        import csv
        manifest = list(csv.DictReader(open(DATA / "manifest.csv", encoding="utf-8")))
        for r in manifest:
            if r["seller"] != DEMO_SELLER or r["doc_id"] in sample_ids or r["error"]:
                continue
            g = _gt(r["doc_id"])
            inv = Invoice(**g["invoice"])
            apply_profile(inv, biz.profile())
            path = DATA / "documents" / g["file"]
            doc = Document(business_id=biz.id, filename=path.name, file_type=path.suffix.lstrip("."),
                           content_encrypted=service.encrypt(path.read_bytes()), status="done")
            db.add(doc)
            db.flush()
            row = InvoiceRow(business_id=biz.id, document_id=doc.id, invoice_number=inv.number, type_code=inv.type_code,
                             issue_date=inv.issue_date.isoformat(), buyer_name=inv.buyer.legal_name,
                             total_incl_vat=float(inv.total_incl_vat), status="approved", data=inv.model_dump(mode="json"),
                             extractor="imported history")
            db.add(row)
            db.flush()
            db.add(XmlExport(invoice_id=row.id, xml=to_ubl(inv).decode()))
            key = " ".join(inv.buyer.legal_name.lower().split())
            if inv.buyer.trn and not db.scalar(select(Partner).where(Partner.business_id == biz.id, Partner.legal_name == inv.buyer.legal_name)):
                from app.validation.uae_checks import _name_key
                db.add(Partner(business_id=biz.id, name_key=_name_key(inv.buyer.legal_name), legal_name=inv.buyer.legal_name, trn=inv.buyer.trn))
        service.audit(db, biz.id, None, "business", biz.id, "demo data created")
        db.commit()
    finally:
        db.close()


def sample_path(doc_id: str) -> Path:
    g = _gt(doc_id)
    return DATA / "documents" / g["file"]


def ensure_products():
    """Demo only: gives each demo business a product list with HS and service codes if it has none yet.
    The demo businesses sell from the synthetic catalogue, so the list is that catalogue."""
    from data_generator import catalog as C
    from app.web.db import Business, Product, SessionLocal
    with SessionLocal() as db:
        for biz in db.query(Business).all():
            if biz.products:
                continue
            for items, kind in ((C.GOODS, "G"), (C.SERVICES, "S")):
                for en, ar, code, _, _ in items:
                    db.add(Product(business_id=biz.id, name=en, name_ar=ar, kind=kind, code=code))
        db.commit()
