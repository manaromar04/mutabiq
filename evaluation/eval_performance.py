"""Measures processing time of each pipeline stage except the LLM call (NFR4).

    python -m evaluation.eval_performance
"""
import json
import statistics
import time
from pathlib import Path

from app.anomaly import History, detect
from app.extraction.extractors import SpreadsheetExtractor
from app.mapping.ubl import to_ubl
from app.models import Invoice
from app.profile import apply_profile
from app.validation.schematron import validate_xml
from app.validation.uae_checks import run_checks

DATA = Path("data/synthetic")


def main():
    profiles = json.loads((DATA / "seller_profiles.json").read_text(encoding="utf-8"))
    t = {"xml_mapping": [], "official_validation": [], "uae_checks": [], "anomaly_detection": [], "spreadsheet_read": []}
    validate_xml(to_ubl(Invoice(**json.loads(next((DATA / "ground_truth").glob("*.json")).read_text())["invoice"])))  # warm-up
    h = History()
    for f in sorted((DATA / "ground_truth").glob("*.json")):
        g = json.loads(f.read_text(encoding="utf-8"))
        inv = Invoice(**g["invoice"])
        apply_profile(inv, profiles[inv.seller.trn])
        s = time.perf_counter(); x = to_ubl(inv); t["xml_mapping"].append(time.perf_counter() - s)
        s = time.perf_counter(); validate_xml(x); t["official_validation"].append(time.perf_counter() - s)
        s = time.perf_counter(); run_checks(inv, {}); t["uae_checks"].append(time.perf_counter() - s)
        s = time.perf_counter(); detect(h, inv); t["anomaly_detection"].append(time.perf_counter() - s)
        h.add(g["doc_id"], inv)
        if g["variant"] == "xlsx":
            s = time.perf_counter(); SpreadsheetExtractor().extract(DATA / "documents" / g["file"]); t["spreadsheet_read"].append(time.perf_counter() - s)
    out = {k: {"mean_ms": round(1000 * statistics.mean(v), 1), "p95_ms": round(1000 * sorted(v)[int(0.95 * len(v)) - 1], 1),
               "max_ms": round(1000 * max(v), 1), "n": len(v)} for k, v in t.items()}
    Path("evaluation/results/performance.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
