"""Evaluates validation, UAE checks and anomaly detection on the ground-truth invoices (objectives O4 and O5).

    python -m evaluation.eval_detection

Each document is processed in upload order, exactly as Mutabiq would: profile
applied, official rules, UAE checks, then anomaly detection against the history
of earlier documents. Results are compared with the planted errors.
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from app.anomaly import History, detect
from app.mapping.ubl import to_ubl
from app.models import Invoice
from app.profile import apply_profile
from app.validation.schematron import validate_xml
from app.validation.uae_checks import run_checks

DATA = Path("data/synthetic")
OUT = Path("evaluation/results")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    profiles = json.loads((DATA / "seller_profiles.json").read_text(encoding="utf-8"))
    hist = History()
    partners: dict = {}
    rows = []
    for f in sorted((DATA / "ground_truth").glob("*.json")):
        g = json.loads(f.read_text(encoding="utf-8"))
        inv = Invoice(**g["invoice"])
        apply_profile(inv, profiles[inv.seller.trn])
        official = [r for r in validate_xml(to_ubl(inv)) if r.severity == "fatal"]
        uae = [r for r in run_checks(inv, {"profile": profiles[inv.seller.trn], "partners": partners, "today": date(2026, 12, 1)})
               if r.severity == "fatal"]
        anomalies = detect(hist, inv)
        hist.add(g["doc_id"], inv)
        truth = g["errors"][0]["type"] if g["errors"] else "clean"
        rows.append({"doc_id": g["doc_id"], "truth": truth, "variant": g["variant"], "language": g["language"],
                     "official_fail": bool(official), "official_rules": ";".join(sorted({r.rule_id for r in official})),
                     "uae_fail": bool(uae), "uae_checks": ";".join(sorted({r.check_id for r in uae})),
                     "duplicate": any(a.kind == "duplicate" for a in anomalies),
                     "unusual": any(a.kind == "unusual_amount" for a in anomalies)})

    with open(OUT / "detection_per_document.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def pr(pred_key, positives):
        tp = sum(1 for r in rows if r[pred_key] and r["truth"] in positives)
        fp = sum(1 for r in rows if r[pred_key] and r["truth"] not in positives)
        fn = sum(1 for r in rows if not r[pred_key] and r["truth"] in positives)
        p = tp / (tp + fp) if tp + fp else 1.0
        rc = tp / (tp + fn) if tp + fn else 1.0
        return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(rc, 3)}

    official_types = {"vat_miscalculated", "total_mismatch", "line_total_wrong", "buyer_trn_short", "buyer_trn_bad_format", "buyer_trn_missing"}
    rule_types = official_types | {"due_before_issue"}
    for r in rows:
        r["any_rule"] = r["official_fail"] or r["uae_fail"]
        r["any_flag"] = r["any_rule"] or r["duplicate"] or r["unusual"]
    summary = {
        "documents": len(rows),
        "planted_errors": sum(1 for r in rows if r["truth"] != "clean"),
        "official_rules_only": pr("official_fail", official_types),
        "official_rules_on_all_rule_errors": pr("official_fail", rule_types),
        "uae_checks_on_all_rule_errors": pr("uae_fail", rule_types),
        "validation_combined_O4": pr("any_rule", rule_types),
        "duplicate_detector": pr("duplicate", {"duplicate_invoice"}),
        "unusual_amount_detector": pr("unusual", {"unusual_amount"}),
        "anomaly_combined_O5": pr2(rows),
        "all_errors_any_component": pr("any_flag", set(r["truth"] for r in rows) - {"clean"}),
        "caught_by_type": {t: f"{sum(1 for r in rows if r['truth']==t and r['any_flag'])}/{c}"
                           for t, c in Counter(r["truth"] for r in rows).items() if t != "clean"},
        "clean_documents_flagged": sum(1 for r in rows if r["truth"] == "clean" and r["any_flag"]),
    }
    (OUT / "detection_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


def pr2(rows):
    pos = {"duplicate_invoice", "unusual_amount"}
    pred = lambda r: r["duplicate"] or r["unusual"]
    tp = sum(1 for r in rows if pred(r) and r["truth"] in pos)
    fp = sum(1 for r in rows if pred(r) and r["truth"] not in pos)
    fn = sum(1 for r in rows if not pred(r) and r["truth"] in pos)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0}


if __name__ == "__main__":
    main()
