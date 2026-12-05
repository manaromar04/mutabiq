"""Mutabiq's own UAE checks.

The official PINT AE rules check that an invoice is well-formed and adds up.
These checks add what a UAE accountant would also look at, and each one
explains the problem in plain language so a non-technical user can fix it.
They run on the internal invoice model, before and alongside XML validation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Callable, Optional

from app.models import Invoice, money

TRN_RE = re.compile(r"^1\d{12}03$")          # same pattern as official rule ibr-132-ae
IBAN_RE = re.compile(r"^AE\d{21}$")
VAT_START = date(2018, 1, 1)


@dataclass
class CheckResult:
    check_id: str
    severity: str        # "fatal" blocks export, "warning" asks for a look
    field: str
    message: str


Check = Callable[[Invoice, dict], Optional[CheckResult]]
CHECKS: list[tuple[str, str, Check]] = []


def check(check_id: str, title: str):
    def wrap(fn: Check):
        CHECKS.append((check_id, title, fn))
        return fn
    return wrap


def _r(cid, sev, field, msg):
    return CheckResult(cid, sev, field, msg)


# ---------------------------------------------------------------- party checks
@check("UAE-01", "Seller TRN format")
def seller_trn(inv, ctx):
    t = inv.seller.trn
    if not t or not TRN_RE.match(t):
        return _r("UAE-01", "fatal", "seller.trn", f"Seller TRN must be 15 digits, start with 1 and end with 03; found '{t or 'nothing'}'.")


@check("UAE-02", "Buyer TRN present")
def buyer_trn_present(inv, ctx):
    if not inv.buyer.trn:
        known = (ctx.get("partners") or {}).get(_name_key(inv.buyer.legal_name))
        hint = f" Your customer list has {known} for this customer; enter it if it is still correct." if known else ""
        return _r("UAE-02", "fatal", "buyer.trn", "Buyer TRN is missing. B2B tax invoices must show the customer's TRN." + hint)


@check("UAE-03", "Buyer TRN format")
def buyer_trn_format(inv, ctx):
    t = inv.buyer.trn
    if t and not TRN_RE.match(t):
        n = len(re.sub(r"\D", "", t))
        why = f"{n} digits were found" if n != 15 else "it must start with 1 and end with 03"
        return _r("UAE-03", "fatal", "buyer.trn", f"Buyer TRN '{t}' is not valid: {why}.")


@check("UAE-04", "Seller and buyer differ")
def same_party(inv, ctx):
    if inv.seller.trn and inv.seller.trn == inv.buyer.trn:
        return _r("UAE-04", "fatal", "buyer.trn", "Seller and buyer have the same TRN. An invoice cannot be issued to yourself.")


@check("UAE-05", "Seller matches business profile")
def seller_profile(inv, ctx):
    p = ctx.get("profile")
    if p and inv.seller.trn and p.get("trn") and inv.seller.trn != p["trn"]:
        return _r("UAE-05", "fatal", "seller.trn", f"Seller TRN {inv.seller.trn} does not match your business profile ({p['trn']}).")


@check("UAE-06", "Buyer matches known customer")
def buyer_partner(inv, ctx):
    partners = ctx.get("partners") or {}
    known = partners.get(_name_key(inv.buyer.legal_name))
    if known and inv.buyer.trn and known != inv.buyer.trn:
        return _r("UAE-06", "warning", "buyer.trn", f"This customer was saved before with TRN {known}, but this invoice shows {inv.buyer.trn}.")


@check("UAE-07", "Seller trade licence")
def trade_licence(inv, ctx):
    if not inv.seller.trade_license:
        return _r("UAE-07", "fatal", "seller.trade_license", "Seller trade licence number is missing. Add it to your business profile once.")


# ---------------------------------------------------------------- date checks
@check("UAE-08", "Issue date not in the future")
def future_date(inv, ctx):
    today = ctx.get("today") or date.today()
    if inv.issue_date > today:
        return _r("UAE-08", "fatal", "issue_date", f"Issue date {inv.issue_date} is in the future.")


@check("UAE-09", "Issue date after VAT start")
def old_date(inv, ctx):
    if inv.issue_date < VAT_START:
        return _r("UAE-09", "fatal", "issue_date", f"Issue date {inv.issue_date} is before UAE VAT started (1 January 2018).")


@check("UAE-10", "Due date after issue date")
def due_date(inv, ctx):
    if inv.due_date and inv.due_date < inv.issue_date:
        return _r("UAE-10", "fatal", "due_date", f"Due date {inv.due_date} is before the issue date {inv.issue_date}.")


# ---------------------------------------------------------------- amount checks
@check("UAE-11", "Line totals = quantity x price")
def line_totals(inv, ctx):
    for i, l in enumerate(inv.lines, 1):
        if l.stated_net is not None and money(l.stated_net) != l.net:
            return _r("UAE-11", "fatal", f"lines[{i}].net", f"Line {i}: {l.quantity} x {l.unit_price} = {l.net}, but the invoice shows {money(l.stated_net)}.")


@check("UAE-12", "VAT is 5% of the taxable amount")
def vat_amount(inv, ctx):
    if inv.stated_vat is None:
        return None
    expected = money(sum((v for _, v in inv.vat_breakdown.values()), Decimal(0)))
    if abs(money(inv.stated_vat) - expected) > Decimal("0.01") * len(inv.lines):
        base = inv.total_excl_vat
        return _r("UAE-12", "fatal", "vat", f"VAT should be 5% of {base} = {expected}, but the invoice shows {money(inv.stated_vat)}.")


@check("UAE-13", "Total = taxable + VAT")
def grand_total(inv, ctx):
    if inv.stated_total_incl_vat is None:
        return None
    excl = inv.stated_total_excl_vat if inv.stated_total_excl_vat is not None else inv.total_excl_vat
    vat = inv.stated_vat if inv.stated_vat is not None else inv.total_vat
    if money(inv.stated_total_incl_vat) != money(excl + vat):
        return _r("UAE-13", "fatal", "total_incl_vat", f"Total should be {money(excl)} + {money(vat)} = {money(excl + vat)}, but the invoice shows {money(inv.stated_total_incl_vat)}.")


@check("UAE-14", "Standard rate is 5%")
def standard_rate(inv, ctx):
    for i, l in enumerate(inv.lines, 1):
        if l.vat_category == "S" and l.vat_rate != Decimal("5"):
            return _r("UAE-14", "fatal", f"lines[{i}].vat_rate", f"Line {i} is standard-rated but uses {l.vat_rate}% VAT. The UAE standard rate is 5%.")


@check("UAE-15", "Positive quantities and prices")
def positive(inv, ctx):
    for i, l in enumerate(inv.lines, 1):
        if l.quantity <= 0 or l.unit_price < 0:
            return _r("UAE-15", "fatal", f"lines[{i}]", f"Line {i} has quantity {l.quantity} and price {l.unit_price}. Use a credit note for returns instead of negative values.")


@check("UAE-16", "At least one line")
def has_lines(inv, ctx):
    if not inv.lines:
        return _r("UAE-16", "fatal", "lines", "The invoice has no line items.")


# ---------------------------------------------------------------- document checks
@check("UAE-17", "Credit note references its invoice")
def credit_ref(inv, ctx):
    if inv.type_code == "381" and not inv.original_invoice_number:
        return _r("UAE-17", "fatal", "original_invoice_number", "A credit note must state which invoice it corrects.")


@check("UAE-18", "Goods have HS codes, services have SAC codes")
def classification(inv, ctx):
    for i, l in enumerate(inv.lines, 1):
        if l.goods_or_services == "G" and not l.hs_code:
            return _r("UAE-18", "warning", f"lines[{i}].hs_code", f"Line {i} is goods but has no HS code. A placeholder will be used; add the real code if you know it.")
        if l.goods_or_services == "S" and not l.service_code:
            return _r("UAE-18", "warning", f"lines[{i}].service_code", f"Line {i} is a service but has no service accounting code.")


@check("UAE-19", "IBAN format")
def iban(inv, ctx):
    if inv.iban and not IBAN_RE.match(inv.iban.replace(" ", "")):
        return _r("UAE-19", "warning", "iban", f"IBAN '{inv.iban}' is not a valid UAE IBAN (AE + 21 digits).")


@check("UAE-20", "Currency")
def currency(inv, ctx):
    if inv.currency != "AED":
        return _r("UAE-20", "warning", "currency", f"Invoice is in {inv.currency}. The VAT amount must also be shown in AED.")


def _name_key(name: str) -> str:
    return re.sub(r"\W+", " ", (name or "").lower()).strip()


def run_checks(inv: Invoice, ctx: dict | None = None) -> list[CheckResult]:
    ctx = ctx or {}
    out = []
    for _, _, fn in CHECKS:
        r = fn(inv, ctx)
        if r:
            out.append(r)
    return out
