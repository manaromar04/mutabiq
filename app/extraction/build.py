"""Turns raw extracted fields into Mutabiq's internal Invoice model."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.extraction.normalise import norm_amount, norm_date, norm_qty, norm_text, norm_trn
from app.models import Invoice, InvoiceLine, Party

REVIEW_THRESHOLD = 0.85   # fields the model is less sure about than this go to human review

CITY_TO_EMIRATE = {"dubai": "DXB", "دبي": "DXB", "abu dhabi": "AUH", "أبوظبي": "AUH", "ابوظبي": "AUH", "al ain": "AUH",
                   "العين": "AUH", "sharjah": "SHJ", "الشارقة": "SHJ", "ajman": "AJM", "عجمان": "AJM",
                   "umm al quwain": "UAQ", "أم القيوين": "UAQ", "ras al khaimah": "RAK", "رأس الخيمة": "RAK",
                   "fujairah": "FUJ", "الفجيرة": "FUJ"}


def emirate_of(city: str | None, default: str | None = None) -> str | None:
    c = (city or "").strip().lower()
    for k, v in CITY_TO_EMIRATE.items():
        if k in c:
            return v
    return default


def build_invoice(raw: dict, profile: dict | None = None, partners: dict | None = None) -> tuple[Invoice, dict]:
    """Returns (invoice, field_confidence). Seller details come from the profile when the document is unclear."""
    profile = profile or {}
    conf = {k: float(v) for k, v in (raw.get("confidence") or {}).items() if isinstance(v, (int, float))}
    lines = []
    for l in raw.get("lines") or []:
        q, p, n = norm_qty(l.get("quantity")), norm_amount(l.get("unit_price")), norm_amount(l.get("line_total"))
        if q is None and p is None:
            continue
        q = q if q is not None else Decimal(1)
        p = p if p is not None else (n / q if n is not None and q else Decimal(0))
        if n is not None and p:
            net = (q * p).quantize(Decimal("0.01"))
            if abs(n - net) > Decimal("0.02") and abs(n - (net * Decimal("1.05")).quantize(Decimal("0.01"))) <= Decimal("0.02"):
                n = net        # the layout prints a line total including VAT next to the net amount; the net is wanted
        lines.append(InvoiceLine(description=norm_text(l.get("description")) or "Item", quantity=q, unit_price=p,
                                 stated_net=n if n is not None and n != (q * p).quantize(Decimal("0.01")) else None))
    seller_trn = norm_trn(raw.get("seller_trn")) or profile.get("trn")
    buyer_name = norm_text(raw.get("buyer_name"))
    inv = Invoice(
        number=norm_text(raw.get("invoice_number")) or "UNKNOWN",
        issue_date=norm_date(raw.get("issue_date")) or date.today(),
        due_date=norm_date(raw.get("due_date")),
        type_code="381" if str(raw.get("document_type") or "").strip() == "381" else "380",
        seller=Party(legal_name=norm_text(raw.get("seller_name")) or profile.get("legal_name_en", ""), trn=seller_trn,
                     street=norm_text(raw.get("seller_address")), city=norm_text(raw.get("seller_city")),
                     emirate=emirate_of(raw.get("seller_city"), profile.get("emirate", "DXB")),
                     trade_license=norm_text(raw.get("seller_trade_license")) or None),
        buyer=Party(legal_name=buyer_name, trn=norm_trn(raw.get("buyer_trn")), street=norm_text(raw.get("buyer_address")),
                    city=norm_text(raw.get("buyer_city")), emirate=emirate_of(raw.get("buyer_city"), "") or ""),
        lines=lines,
        iban=(norm_text(raw.get("iban")).replace(" ", "") or None),
        payment_terms=norm_text(raw.get("payment_terms")) or None,
        original_invoice_number=norm_text(raw.get("original_invoice_number")) or None,
        currency=(norm_text(raw.get("currency")) or "AED")[:3].upper().replace("DHS", "AED").replace("د.إ", "AED"),
        stated_total_excl_vat=norm_amount(raw.get("total_excl_vat")),
        stated_vat=norm_amount(raw.get("vat_amount")),
        stated_total_incl_vat=norm_amount(raw.get("total_incl_vat")),
    )
    if inv.currency not in ("AED", "USD", "EUR", "GBP", "SAR"):
        inv.currency = "AED"
    return inv, conf


def low_confidence(conf: dict) -> list[str]:
    return sorted(k for k, v in conf.items() if v < REVIEW_THRESHOLD)
