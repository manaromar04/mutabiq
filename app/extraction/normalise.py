"""Normalisation: turns values as printed into one standard form.

Invoices write the same thing in many ways: 12/10/2026, 2026-10-12,
12 October 2026, ١٢ أكتوبر ٢٠٢٦; 1,234.50 and ١٢٣٤٫٥٠; "TRN: 1002 3456 7800 003".
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

EASTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")
MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], 1)}
MONTHS.update({m[:3].lower(): i for m, i in list(MONTHS.items())})
AR_MONTHS = {m: i for i, m in enumerate(
    ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"], 1)}


def western_digits(s: str) -> str:
    return (s or "").translate(EASTERN)


def norm_amount(v) -> Optional[Decimal]:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v)).quantize(Decimal("0.01"))
    s = western_digits(str(v))
    s = re.sub(r"[^\d.,\-]", "", s)
    if s.count(",") and s.count("."):
        s = s.replace(",", "")
    elif s.count(",") == 1 and len(s.split(",")[1]) == 2:
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return Decimal(s).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def norm_qty(v) -> Optional[Decimal]:
    a = norm_amount(v)
    if a is None:
        return None
    a = a.normalize()
    # normalize() writes 20 as 2E+1, which a form would read back as 21
    return a.quantize(Decimal(1)) if a == a.to_integral_value() else a


def norm_trn(v) -> Optional[str]:
    if not v:
        return None
    d = re.sub(r"\D", "", western_digits(str(v)))
    return d or None


def norm_date(v) -> Optional[date]:
    if not v:
        return None
    if isinstance(v, date):
        return v
    s = western_digits(str(v)).strip()
    for m, i in AR_MONTHS.items():
        if m in s:
            nums = re.findall(r"\d+", s)
            if len(nums) >= 2:
                return date(int(nums[-1]), i, int(nums[0]))
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %B %Y", "%d %b %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def norm_text(v) -> str:
    return re.sub(r"\s+", " ", western_digits(str(v or ""))).strip()
