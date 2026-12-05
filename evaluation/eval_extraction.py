"""Field-level extraction accuracy against the ground truth (objective O3).

    python -m evaluation.eval_extraction --llm gemini            # all 312 documents
    python -m evaluation.eval_extraction --llm tesseract         # OCR baseline
    python -m evaluation.eval_extraction --llm claude --limit 50 # comparison sample

A field counts as correct when the normalised extracted value equals the value
printed on the document (including printed mistakes, which must be copied, not fixed).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import time
from collections import defaultdict
from pathlib import Path

from app.extraction.extractors import extractor_for
from app.extraction.normalise import norm_amount, norm_date, norm_qty, norm_text, norm_trn
from app.models import Invoice

DATA = Path("data/synthetic")
OUT = Path("evaluation/results")


def _num(s):
    return "".join(ch for ch in norm_text(s).upper() if ch.isalnum())


def _name(s):
    return " ".join(norm_text(s).lower().replace(".", " ").split())


def printed_truth(g: dict) -> dict:
    inv = Invoice(**g["invoice"])
    excl = inv.stated_total_excl_vat if inv.stated_total_excl_vat is not None else inv.total_excl_vat
    vat = inv.stated_vat if inv.stated_vat is not None else inv.total_vat
    incl = inv.stated_total_incl_vat if inv.stated_total_incl_vat is not None else excl + vat
    return {
        "document_type": inv.type_code, "invoice_number": _num(inv.number), "issue_date": inv.issue_date,
        "due_date": inv.due_date if inv.type_code == "380" else None,
        "seller_name": {_name(inv.seller.legal_name), _name(inv.seller.legal_name_alt or inv.seller.legal_name)},
        "buyer_name": {_name(inv.buyer.legal_name), _name(inv.buyer.legal_name_alt or inv.buyer.legal_name)},
        "seller_trn": inv.seller.trn, "buyer_trn": inv.buyer.trn,
        "total_excl_vat": excl, "vat_amount": vat, "total_incl_vat": incl,
        "lines": [(l.quantity.normalize(), l.unit_price, l.stated_net if l.stated_net is not None else l.net) for l in inv.lines],
    }


def score(raw: dict, t: dict) -> dict[str, bool]:
    r = {
        "document_type": str(raw.get("document_type") or "380").strip() == t["document_type"],
        "invoice_number": _num(raw.get("invoice_number")) == t["invoice_number"],
        "issue_date": norm_date(raw.get("issue_date")) == t["issue_date"],
        "seller_name": _name(raw.get("seller_name")) in t["seller_name"],
        "buyer_name": _name(raw.get("buyer_name")) in t["buyer_name"],
        "seller_trn": norm_trn(raw.get("seller_trn")) == t["seller_trn"],
        "buyer_trn": norm_trn(raw.get("buyer_trn")) == t["buyer_trn"],
        "total_excl_vat": norm_amount(raw.get("total_excl_vat")) == t["total_excl_vat"],
        "vat_amount": norm_amount(raw.get("vat_amount")) == t["vat_amount"],
        "total_incl_vat": norm_amount(raw.get("total_incl_vat")) == t["total_incl_vat"],
    }
    if t["due_date"] is not None or raw.get("due_date"):
        r["due_date"] = norm_date(raw.get("due_date")) == t["due_date"]
    lines = raw.get("lines") or []
    r["line_count"] = len(lines) == len(t["lines"])
    for i, (q, p, n) in enumerate(t["lines"]):
        l = lines[i] if i < len(lines) else {}
        r[f"line{i+1}_quantity"] = norm_qty(l.get("quantity")) == q
        r[f"line{i+1}_unit_price"] = norm_amount(l.get("unit_price")) == p
        r[f"line{i+1}_line_total"] = norm_amount(l.get("line_total")) == n
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="gemini", choices=["gemini", "claude", "tesseract"])
    ap.add_argument("--limit", type=int, default=0, help="stratified sample size (0 = all)")
    ap.add_argument("--sleep", type=float, default=0.0, help="seconds between API calls (free-tier rate limits)")
    ap.add_argument("--workers", type=int, default=1, help="documents read in parallel (API extractors only)")
    ap.add_argument("--cached-only", action="store_true",
                    help="score only documents that already have a cached answer (a sample when the API quota ran out)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    gts = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "ground_truth").glob("*.json"))]
    gts = [g for g in gts if not g.get("duplicate_of")]           # duplicates repeat an earlier document
    if a.limit:
        rng = random.Random(7)
        by = defaultdict(list)
        for g in gts:
            by[(g["variant"], g["language"])].append(g)
        pick = []
        while len(pick) < a.limit and any(by.values()):
            for k in sorted(by):
                if by[k] and len(pick) < a.limit:
                    pick.append(by[k].pop(rng.randrange(len(by[k]))))
        gts = sorted(pick, key=lambda g: g["doc_id"])
    if a.cached_only:
        from app.extraction.extractors import is_cached
        gts = [g for g in gts if g["file"].endswith(".xlsx") or is_cached(extractor_for(DATA / "documents" / g["file"], a.llm),
                                                                         DATA / "documents" / g["file"])]

    def read(g):
        path = DATA / "documents" / g["file"]
        ex = extractor_for(path, a.llm)
        t0 = time.time()
        try:
            raw, err = ex.extract(path), ""
        except Exception as e:
            raw, err = {}, f"{type(e).__name__}: {e}"[:200]
        took = time.time() - t0
        if a.sleep and ex.name != "spreadsheet":
            time.sleep(a.sleep)
        return ex, raw, err, took

    if a.workers > 1:
        from concurrent.futures import ThreadPoolExecutor
        results = ThreadPoolExecutor(a.workers).map(read, gts)
    else:
        results = map(read, gts)

    rows, timings = [], []
    for i, (g, (ex, raw, err, took)) in enumerate(zip(gts, results), 1):
        timings.append(took)
        s = score(raw, printed_truth(g))
        conf = raw.get("confidence") or {}
        for field, ok in s.items():
            base = field.split("_", 1)[1] if field.startswith("line") and field[4:5].isdigit() else field
            rows.append({"doc_id": g["doc_id"], "variant": g["variant"], "language": g["language"], "layout": g["layout"],
                         "extractor": ex.name, "field": field, "field_group": base, "correct": int(ok),
                         "confidence": conf.get(field if field in conf else "lines", ""), "error": err})
        print(f"[{i}/{len(gts)}] {g['doc_id']} {g['variant']:5s} {g['language']} {sum(s.values())}/{len(s)} {err}", flush=True)

    tag = a.llm + (f"_n{a.limit}" if a.limit else "")
    with open(OUT / f"extraction_fields_{tag}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def acc(filter_fn):
        sel = [r for r in rows if filter_fn(r)]
        return round(sum(r["correct"] for r in sel) / len(sel), 4) if sel else None

    docs = defaultdict(list)
    for r in rows:
        docs[r["doc_id"]].append(r["correct"])
    summary = {
        "extractor": a.llm, "documents": len(gts), "fields_scored": len(rows),
        "field_accuracy_overall": acc(lambda r: True),
        "field_accuracy_digital_pdf_O3": acc(lambda r: r["variant"] == "pdf"),
        "field_accuracy_scanned_O3": acc(lambda r: r["variant"] in ("scan", "photo")),
        "by_variant": {v: acc(lambda r, v=v: r["variant"] == v) for v in ("pdf", "scan", "photo", "xlsx")},
        "field_accuracy_pdf_and_images": acc(lambda r: r["variant"] != "xlsx"),
        # spreadsheets are read directly, so they are left out of the language comparison
        "by_language": {v: acc(lambda r, v=v: r["language"] == v and r["variant"] != "xlsx") for v in ("en", "ar", "bi")},
        "by_field": {f: acc(lambda r, f=f: r["field_group"] == f) for f in sorted({r["field_group"] for r in rows})},
        "documents_fully_correct": round(sum(all(v) for v in docs.values()) / len(docs), 4),
        "mean_seconds_per_document": round(sum(timings) / len(timings), 2),
        # real calls only: answers from the cache and spreadsheets take almost no time
        "mean_seconds_per_api_call": round(sum(t for t in timings if t > 0.5) / max(1, sum(1 for t in timings if t > 0.5)), 2),
    }
    prev = OUT / f"extraction_summary_{tag}.json"
    if summary["mean_seconds_per_document"] < 0.05 and prev.exists():
        # every answer came from the cache, so this run did not time the extractor; keep the first run's timing
        summary["mean_seconds_per_document"] = json.loads(prev.read_text())["mean_seconds_per_document"] or summary["mean_seconds_per_document"]
    (OUT / f"extraction_summary_{tag}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
