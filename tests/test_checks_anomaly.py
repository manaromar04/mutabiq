"""Tests for Mutabiq's own UAE checks and anomaly detection."""
from datetime import date, timedelta
from decimal import Decimal as D

from app.anomaly import History, detect
from app.validation.uae_checks import CHECKS, run_checks
from tests.test_validation import sample_invoice


def ids(inv, **ctx):
    return {r.check_id for r in run_checks(inv, ctx)}


def test_at_least_15_checks():
    assert len(CHECKS) >= 15


def test_clean_invoice_passes():
    assert not [r for r in run_checks(sample_invoice(), {"today": date(2026, 12, 1)}) if r.severity == "fatal"]


def test_due_before_issue():
    inv = sample_invoice(due_date=date(2026, 10, 1))
    assert "UAE-10" in ids(inv)


def test_short_trn_message_is_plain():
    inv = sample_invoice()
    inv.buyer.trn = "10045678900003"
    msg = [r.message for r in run_checks(inv) if r.check_id == "UAE-03"][0]
    assert "14 digits" in msg


def test_wrong_vat():
    assert "UAE-12" in ids(sample_invoice(stated_vat=D("99.00")))


def test_duplicate_detected():
    h = History()
    inv = sample_invoice()
    h.add("doc_1", inv)
    assert any(a.kind == "duplicate" for a in detect(h, inv))


def test_unusual_amount_detected():
    h = History()
    base = sample_invoice()
    for i in range(120):
        inv = sample_invoice(number=f"N{i}", issue_date=base.issue_date + timedelta(days=i))
        inv.lines[0].quantity = D(3 + (i * 7) % 11)
        inv.lines[1].quantity = D(1 + (i * 3) % 5)
        h.add(f"d{i}", inv)
    big = sample_invoice(number="BIG-1")
    big.lines[0].quantity = D(300)
    assert any(a.kind == "unusual_amount" for a in detect(h, big))


def test_quantity_round_trip_keeps_round_numbers():
    from app.extraction.normalise import norm_qty
    for v in ["20", "100", "2.50", "1"]:
        q = norm_qty(v)
        assert norm_qty(str(q)) == q and "E" not in str(q)


def test_missing_buyer_trn_suggests_known_partner():
    from app.validation.uae_checks import _name_key
    inv = sample_invoice()
    known = inv.buyer.trn
    inv.buyer.trn = None
    msgs = [r for r in run_checks(inv, {"partners": {_name_key(inv.buyer.legal_name): known}}) if r.check_id == "UAE-02"]
    assert msgs and known in msgs[0].message


def test_line_total_including_vat_is_read_as_net():
    from app.extraction.build import build_invoice
    raw = {"invoice_number": "INV1", "issue_date": "2026-05-01", "seller_trn": "100000000000003",
           "buyer_name": "Buyer LLC", "buyer_trn": "100000000000103",
           "lines": [{"description": "Cement", "quantity": "10", "unit_price": "20.00", "line_total": "210.00"},
                     {"description": "Sand", "quantity": "3", "unit_price": "10.00", "line_total": "35.00"}]}
    inv, _ = build_invoice(raw)
    assert inv.lines[0].stated_net is None          # 210 = 200 + 5% VAT, so it is the gross total, not an error
    assert inv.lines[1].stated_net == D("35.00")    # a real mistake (3 x 10 = 30) is still kept and flagged


def test_item_codes_filled_from_product_list():
    from app.profile import apply_profile
    inv = sample_invoice()
    for l in inv.lines:
        l.hs_code = l.service_code = None
    inv.lines[0].description = "زيت محرك 4 -30W5 لتر"      # Arabic read back with the numbers reordered
    products = [{"name": "Engine oil 5W-30 4 L", "name_ar": "زيت محرك 5W-30 4 لتر", "kind": "G", "code": "271019"}]
    filled = apply_profile(inv, {"products": products})
    assert inv.lines[0].hs_code == "271019" and "lines.item_codes" in filled
    assert all(not l.hs_code for l in inv.lines[1:])            # no guess for items that are not in the list
