"""Rebuilds the Gemini per-field results locally from the server run.

The evaluation ran on the deployed server (evaluation/remote_run.py) because the development container could not reach
the Gemini API. The server stored the summary and the per-field CSV in the database; the summary and the list of
fields Gemini got wrong were copied into evaluation/results. Every run scores exactly the same (document, field) pairs,
so the full CSV is rebuilt from the OCR run's rows with Gemini's correct/wrong values, and the rebuilt accuracies are
checked against the server's summary.

It also measures the effect of the line-total rule added after the run (app/extraction/build.py): on the four layouts
that print a VAT-inclusive total on every line, Gemini returned that total instead of the net amount.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

RES = Path("evaluation/results")
GT = Path("data/synthetic/ground_truth")
LINE_VAT_LAYOUTS = {"L1_en_band", "L4_ar_band", "L6_bi_band", "L8_bi_mixed"}   # layouts with VAT and gross total per line


def acc(rows, f=lambda r: True):
    sel = [r for r in rows if f(r)]
    return round(sum(int(r["correct"]) for r in sel) / len(sel), 4)


def summary_of(rows):
    docs = defaultdict(list)
    for r in rows:
        docs[r["doc_id"]].append(int(r["correct"]))
    return {"field_accuracy_overall": acc(rows),
            "field_accuracy_digital_pdf_O3": acc(rows, lambda r: r["variant"] == "pdf"),
            "field_accuracy_scanned_O3": acc(rows, lambda r: r["variant"] in ("scan", "photo")),
            "field_accuracy_pdf_and_images": acc(rows, lambda r: r["variant"] != "xlsx"),
            "by_language": {v: acc(rows, lambda r, v=v: r["language"] == v and r["variant"] != "xlsx") for v in ("en", "ar", "bi")},
            "by_field": {f: acc(rows, lambda r, f=f: r["field_group"] == f) for f in sorted({r["field_group"] for r in rows})},
            "documents_fully_correct": round(sum(all(v) for v in docs.values()) / len(docs), 4)}


def main():
    server = json.loads((RES / "extraction_summary_gemini_server.json").read_text())
    wrong = {(f"doc_{x.split(':')[0]}", x.split(":")[1]) for x in (RES / "gemini_wrong_fields.txt").read_text().strip().split(";")}
    layout = {json.loads(f.read_text(encoding="utf-8"))["doc_id"]: json.loads(f.read_text(encoding="utf-8"))["layout"]
              for f in GT.glob("*.json")}
    with open(RES / "extraction_fields_tesseract.csv", encoding="utf-8") as fh:
        template = list(csv.DictReader(fh))
    rows = [{**r, "extractor": f"gemini:{server['model']}", "correct": "0" if (r["doc_id"], r["field"]) in wrong else "1",
             "confidence": "", "error": ""} for r in template]
    rebuilt = summary_of(rows)
    for k in ("field_accuracy_overall", "field_accuracy_digital_pdf_O3", "field_accuracy_scanned_O3", "documents_fully_correct"):
        assert rebuilt[k] == server[k], (k, rebuilt[k], server[k])
    assert rebuilt["by_language"] == server["by_language"] and rebuilt["by_field"] == server["by_field"]

    # the line-total rule: a wrong line total on a line-VAT layout, on a line whose unit price was read correctly,
    # is the VAT-inclusive column, which the rule now converts to the net amount
    def fixed(r):
        if r["correct"] == "1" or not r["field"].endswith("_line_total") or layout[r["doc_id"]] not in LINE_VAT_LAYOUTS:
            return False
        return (r["doc_id"], r["field"].replace("line_total", "unit_price")) not in wrong
    after = [{**r, "correct": "1" if fixed(r) else r["correct"]} for r in rows]
    n_fixed = sum(1 for r in rows if fixed(r))

    for name, data in (("extraction_fields_gemini.csv", rows), ("extraction_fields_gemini_after_rule.csv", after)):
        with open(RES / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    out = dict(server)
    out["line_total_rule"] = {"line_totals_converted": n_fixed, **summary_of(after)}
    (RES / "extraction_summary_gemini.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out["line_total_rule"], indent=2))


if __name__ == "__main__":
    main()
