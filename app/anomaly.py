"""Anomaly detection: problems that are valid in format but wrong in business terms.

Two detectors:

1. Duplicates (rule-based). The same invoice uploaded twice, for example once as
   a PDF and once as a phone photo. Matched on seller TRN + invoice number, or on
   seller + buyer + date + total when the number was misread.

2. Unusual amounts (Isolation Forest). Each invoice is described by a few
   numbers comparing it with the business's own history (how its total and its
   largest line quantity compare with what is normal for that seller and item).
   Isolation Forest (Liu, Ting and Zhou, 2008) learns what "normal" looks like
   from that history without labels and gives each new invoice a score; unusual
   invoices are isolated in fewer random splits.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import IsolationForest

from app.models import Invoice


@dataclass
class Anomaly:
    kind: str          # "duplicate" or "unusual_amount"
    score: float
    message: str


@dataclass
class History:
    """What Mutabiq already knows about a business's past invoices."""
    seen: dict = field(default_factory=dict)          # (seller_trn, number) -> doc id
    fingerprints: dict = field(default_factory=dict)  # (seller, buyer, date, total) -> doc id
    totals: dict = field(default_factory=dict)        # seller_trn -> [log totals]
    item_qty: dict = field(default_factory=dict)      # item key -> [quantities]
    features: list = field(default_factory=list)

    def add(self, doc_id: str, inv: Invoice) -> None:
        self.seen[(inv.seller.trn, _norm_no(inv.number))] = doc_id
        self.fingerprints[_fingerprint(inv)] = doc_id
        if inv.type_code == "380":
            self.features.append(features(self, inv))
            self.totals.setdefault(inv.seller.trn, []).append(math.log1p(float(inv.total_excl_vat)))
            for l in inv.lines:
                self.item_qty.setdefault(_item(l), []).append(float(l.quantity))


def _norm_no(n: str) -> str:
    return "".join(ch for ch in (n or "").upper() if ch.isalnum())


def _fingerprint(inv: Invoice):
    return (inv.seller.trn, inv.buyer.trn, inv.issue_date, str(inv.total_excl_vat))


def _item(line) -> str:
    return (line.hs_code or line.service_code or line.description).strip().lower()


def features(h: History, inv: Invoice) -> list[float]:
    """[total vs seller's median total, largest quantity vs that item's median, number of lines] (log ratios)."""
    seller_totals = h.totals.get(inv.seller.trn, [])
    t = math.log1p(float(inv.total_excl_vat))
    total_dev = t - statistics.median(seller_totals) if seller_totals else 0.0
    q_dev = 0.0
    for l in inv.lines:
        past = h.item_qty.get(_item(l), [])
        if past:
            q_dev = max(q_dev, math.log(float(l.quantity) / max(statistics.median(past), 1.0)))
    return [total_dev, q_dev, float(len(inv.lines))]


def detect(h: History, inv: Invoice, threshold: float = -0.6, min_history: int = 15) -> list[Anomaly]:
    out: list[Anomaly] = []
    dup = h.seen.get((inv.seller.trn, _norm_no(inv.number))) or h.fingerprints.get(_fingerprint(inv))
    if dup:
        out.append(Anomaly("duplicate", 1.0, f"This looks like the same invoice as {dup}, which was already uploaded."))
    if inv.type_code == "380" and len(h.features) >= min_history:
        model = IsolationForest(n_estimators=200, random_state=0).fit(np.array(h.features))
        x = features(h, inv)
        score = float(model.score_samples(np.array([x]))[0])   # lower = more unusual (about -0.4 is normal)
        # Isolation Forest flags anything unusual, including unusually SMALL invoices.
        # Only unusually LARGE ones are a risk, so a flag also needs the total or a quantity to be well above normal.
        if score < threshold and (x[0] > 1.0 or x[1] > 1.5):
            ratio = math.exp(x[1]) if x[1] > 1.5 else math.exp(x[0])
            out.append(Anomaly("unusual_amount", round(-score, 3),
                               f"This invoice is about {ratio:.0f}x larger than usual for this customer or item. Please confirm the quantities."))
    return out
