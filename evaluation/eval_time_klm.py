"""Objective O6: time to process an invoice manually vs with Mutabiq, estimated with the Keystroke-Level Model.

    python -m evaluation.eval_time_klm --llm gemini

The Keystroke-Level Model (Card, Moran and Newell, 1980) predicts the time a skilled user needs for a task from
the operators it involves. Operator times used (from the same paper):
    K  keystroke, average non-secretarial typist (about 40 words per minute)   0.28 s
    P  point with the mouse to a target                                         1.10 s
    B  press or release a mouse button (a click = BB)                           0.10 s
    H  move hand between keyboard and mouse                                     0.40 s
    M  mental preparation (find the value, decide what to do)                   1.35 s

Manual re-keying: for every field the PINT AE spreadsheet needs, the user finds the value on the invoice (M),
clicks the cell (H, P, BB, H) and types the value plus Enter (K per character).

Mutabiq: the user uploads the file (pick, select, upload), waits for processing (measured extraction time),
opens the invoice, checks it (M per header group and per line), corrects every field the extractor got wrong
(taken from the real per-field extraction results: M, P, BB to select, K per character), saves and approves.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from app.models import Invoice

K, P, B, H, M = 0.28, 1.10, 0.10, 0.40, 1.35
DATA = Path("data/synthetic")
OUT = Path("evaluation/results")
CLICK = P + 2 * B


def printed_fields(g: dict) -> dict[str, str]:
    """The values a person would type, as printed on the invoice."""
    inv = Invoice(**g["invoice"])
    excl = inv.stated_total_excl_vat if inv.stated_total_excl_vat is not None else inv.total_excl_vat
    vat = inv.stated_vat if inv.stated_vat is not None else inv.total_vat
    incl = inv.stated_total_incl_vat if inv.stated_total_incl_vat is not None else excl + vat
    f = {"invoice_number": inv.number, "issue_date": inv.issue_date.isoformat(),
         "due_date": inv.due_date.isoformat() if inv.due_date else "", "seller_name": inv.seller.legal_name,
         "seller_trn": inv.seller.trn or "", "buyer_name": inv.buyer.legal_name, "buyer_trn": inv.buyer.trn or "",
         "buyer_address": " ".join(x for x in (inv.buyer.street, inv.buyer.city) if x),
         "total_excl_vat": str(excl), "vat_amount": str(vat), "total_incl_vat": str(incl)}
    for i, l in enumerate(inv.lines, 1):
        f[f"line{i}_description"] = l.description
        f[f"line{i}_quantity"] = str(l.quantity.normalize())
        f[f"line{i}_unit_price"] = str(l.unit_price)
        f[f"line{i}_line_total"] = str(l.stated_net if l.stated_net is not None else l.net)
    return {k: v for k, v in f.items() if v}


def manual_seconds(fields: dict) -> float:
    return 2 * M + sum(M + H + CLICK + H + K * (len(v) + 1) for v in fields.values())   # open template, save at the end


def mutabiq_seconds(fields: dict, wrong: list[str], processing: float) -> float:
    upload = M + CLICK + M + CLICK + CLICK + CLICK          # choose files, pick the file, open, upload
    open_and_check = CLICK + 3 * M + M * sum(1 for k in fields if k.endswith("_description"))   # header groups + each line
    fix = sum(M + CLICK + 2 * B + H + K * (len(fields.get(k, "")) or 6) + H for k in wrong)    # select field, retype
    finish = (CLICK + M if wrong else 0) + CLICK                                                 # save and re-check, approve
    return upload + processing + open_and_check + fix + finish


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="gemini")
    ap.add_argument("--fields", default="", help="per-field results to use (default: extraction_fields_<llm>.csv)")
    a = ap.parse_args()
    summary_llm = json.loads((OUT / f"extraction_summary_{a.llm}.json").read_text())
    wrong, variant = defaultdict(list), {}
    with open(Path(a.fields) if a.fields else OUT / f"extraction_fields_{a.llm}.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            variant[r["doc_id"]] = r["variant"]
            if r["correct"] == "0" and r["field"] not in ("line_count", "document_type"):
                wrong[r["doc_id"]].append(r["field"])
    # the summary's mean includes spreadsheets, which take no extraction time; spread it over PDFs and images only
    n_files = sum(1 for v in variant.values() if v != "xlsx")
    processing = summary_llm.get("mean_seconds_per_api_call") or round(summary_llm["mean_seconds_per_document"] * len(variant) / n_files, 2)
    rows = []
    for doc_id, v in sorted(variant.items()):
        if v == "xlsx":
            continue                      # spreadsheets are not re-keyed by hand in practice; compared on PDFs and images
        g = json.loads((DATA / "ground_truth" / f"{doc_id}.json").read_text(encoding="utf-8"))
        f = printed_fields(g)
        man, mut = manual_seconds(f), mutabiq_seconds(f, wrong[doc_id], processing)
        rows.append({"doc_id": doc_id, "variant": v, "language": g["language"], "fields": len(f),
                     "characters": sum(len(x) for x in f.values()), "fields_to_fix": len(wrong[doc_id]),
                     "manual_s": round(man, 1), "mutabiq_s": round(mut, 1)})

    def stats(sel):
        man = sum(r["manual_s"] for r in sel) / len(sel)
        mut = sum(r["mutabiq_s"] for r in sel) / len(sel)
        return {"documents": len(sel), "manual_mean_s": round(man, 1), "mutabiq_mean_s": round(mut, 1),
                "reduction": round(1 - mut / man, 3)}

    summary = {"method": "Keystroke-Level Model estimate (Card, Moran and Newell, 1980)",
               "operator_seconds": {"K": K, "P": P, "B": B, "H": H, "M": M},
               "extractor": a.llm, "fields_file": a.fields or f"extraction_fields_{a.llm}.csv",
               "processing_seconds_used": processing,
               "all": stats(rows),
               "digital_pdf": stats([r for r in rows if r["variant"] == "pdf"]),
               "scanned_and_photo": stats([r for r in rows if r["variant"] in ("scan", "photo")]),
               "by_language": {lang: stats([r for r in rows if r["language"] == lang]) for lang in ("en", "ar", "bi")},
               "mean_fields_per_invoice": round(sum(r["fields"] for r in rows) / len(rows), 1),
               "mean_characters_per_invoice": round(sum(r["characters"] for r in rows) / len(rows), 1),
               "mean_fields_to_fix": round(sum(r["fields_to_fix"] for r in rows) / len(rows), 2)}
    with open(OUT / f"time_klm_{a.llm}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT / f"time_klm_{a.llm}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
