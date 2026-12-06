"""Business profile: master data an SME enters once in Mutabiq.

PINT AE requires some details that small businesses often leave off their
printed invoices (trade licence, payment means, a due date). Mutabiq fills
these from the seller's profile instead of asking the user every time.
"""
from __future__ import annotations

from datetime import timedelta

import re

from app.models import Invoice

TERM_DAYS = {"Net 15": 15, "Net 30": 30, "Net 60": 60, "Due on receipt": 0}


def apply_profile(inv: Invoice, profile: dict) -> list[str]:
    """Fill missing seller details from the profile. Returns a list of what was filled (for the audit trail)."""
    filled = []
    if not inv.seller.street and profile.get("street"):
        inv.seller.street, inv.seller.city = profile["street"], profile.get("city", "")
        inv.seller.emirate = profile.get("emirate", inv.seller.emirate)
        filled.append("seller.address")
    if not inv.seller.trade_license and profile.get("trade_license"):
        inv.seller.trade_license = profile["trade_license"]
        filled.append("seller.trade_license")
    if not inv.iban and profile.get("iban"):
        inv.iban = profile["iban"]
        filled.append("iban")
    products = profile.get("products") or []
    coded = 0
    for line in inv.lines:
        if line.hs_code or line.service_code:
            continue
        hit = match_product(line.description, products)
        if hit:
            line.goods_or_services = hit["kind"]
            if hit["kind"] == "S":
                line.service_code = hit["code"]
            else:
                line.hs_code = hit["code"]
            coded += 1
    if coded:
        filled.append("lines.item_codes")
    if inv.type_code == "380" and inv.due_date is None:
        terms = inv.payment_terms or profile.get("default_payment_terms") or "Due on receipt"
        inv.due_date = inv.issue_date + timedelta(days=TERM_DAYS.get(terms, 0))
        filled.append("due_date")
    return filled


def _words(text: str) -> set[str]:
    """Words of two or more letters, lower case. Digits are left out because Arabic text read from a PDF
    often comes back with numbers in a different order ("5W-30 4 لتر" can come back as "4 -30W5 لتر")."""
    return {w for w in re.findall(r"[^\W\d_]{2,}", (text or "").lower())}


def match_product(description: str, products: list[dict]) -> dict | None:
    """The product whose English or Arabic name shares the most words with the line description (at least 75%)."""
    d = _words(description)
    if not d:
        return None
    best, best_score = None, 0.0
    for p in products:
        for name in (p.get("name"), p.get("name_ar")):
            n = _words(name)
            if n:
                score = len(d & n) / len(d | n)
                if score > best_score:
                    best, best_score = p, score
    return best if best_score >= 0.75 else None
