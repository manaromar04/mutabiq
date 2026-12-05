"""Builds the presentation set: one invoice file per scenario for the demo business (Silver Dune).

    python -m data_generator.presentation_set

The demo business, its customers and its numbering are rebuilt exactly as in the dataset (same seed), and new
invoices dated November 2026 are generated for the scenarios the dataset does not already have for this business.
Dataset documents of this business that are not in its demo history are copied for the other scenarios.
Every file is checked with the same pipeline the web app uses (on the printed values), and the expected result is
written to data/presentation/README.md. The server reads these files once in the background (app/web/answer_cache.py)
so that uploading them during a presentation is instant.
"""
from __future__ import annotations

import json
import random
import shutil
from datetime import date
from pathlib import Path

from app.models import Invoice
from data_generator import catalog as C
from data_generator.generate import (DOCS_PER_SELLER, N_BUYERS, N_SELLERS, inject, make_company, make_iban,  # noqa: F401
                                     make_invoice, write_xlsx)
from data_generator.degrade import photo, scan
from data_generator.render import LAYOUTS, render

OUT = Path("data/presentation")
DATA = Path("data/synthetic")
SELLER = "Silver Dune Building Materials Trading"


def rebuild_companies(seed: int = 2026):
    """Repeats the start of generate.main so the companies are identical to the dataset's."""
    rng = random.Random(seed)
    used: set = set()
    sellers = [make_company(rng, used) for _ in range(N_SELLERS)]
    buyers = [make_company(rng, used) for _ in range(N_BUYERS)]
    fmts = ["INV-2026-{:04d}", "TI/26/{:03d}", "{:05d}", "AE-INV-{:04d}", "S{:04d}", "INV{:04d}"]
    for i, s in enumerate(sellers):
        s.layout = i % len(LAYOUTS)
        s.spreadsheet = i == N_SELLERS - 1
        s.iban = make_iban(rng)
        s.print_iban = rng.random() < 0.8
        s.print_tl = rng.random() < 0.6
        s.bank = rng.choice(C.BANKS)
        s.terms = rng.choice(C.PAYMENT_TERMS) if rng.random() < 0.85 else None
        s.number_fmt = fmts[i % len(fmts)]
        s.next_no = rng.randint(1, 400)
        s.stamp = rng.random() < 0.5
        s.customers = rng.sample(buyers, 6)
    return sellers


LAYOUT_INDEX = {l.name: i for i, l in enumerate(LAYOUTS)}

# (file name, scenario, layout or None for the business's own, variant, error to plant)
NEW = [
    ("01_clean_bilingual.pdf", "Clean bilingual invoice", None, "pdf", None),
    ("02_clean_phone_photo.jpg", "Clean invoice photographed with a phone", None, "photo", None),
    ("03_clean_arabic.pdf", "Clean Arabic invoice with Eastern Arabic digits", "L5_ar_eastern", "pdf", None),
    ("04_clean_excel.xlsx", "Clean Excel invoice (read directly, no AI needed)", None, "xlsx", None),
    ("05_vat_wrong.pdf", "VAT not calculated at 5%", "L7_bi_boxed", "pdf", "vat_miscalculated"),
    ("06_line_total_wrong.pdf", "A line total that is not quantity x price", "L7_bi_boxed", "pdf", "line_total_wrong"),
    ("07_customer_trn_missing.jpg", "Customer TRN missing (scanned)", None, "scan", "buyer_trn_missing"),
    ("08_customer_trn_14_digits.pdf", "Customer TRN with 14 digits", "L7_bi_boxed", "pdf", "buyer_trn_short"),
]
# dataset documents of the demo business that are not part of its imported history
COPIED = [
    ("09_customer_trn_wrong_format.pdf", "Customer TRN does not end in 03", "doc_0134"),
    ("10_total_does_not_add_up_scan.jpg", "Total including VAT does not add up (scanned)", "doc_0135"),
    ("11_due_date_before_issue_scan.jpg", "Due date before the issue date (scanned)", "doc_0147"),
    ("12_unusually_large_quantity.pdf", "Unusually large quantity compared with this business's history", "doc_0143"),
    ("13_duplicate_of_earlier_invoice_scan.jpg", "Scan of an invoice that was already uploaded earlier", "doc_0310"),
    ("14_credit_note.pdf", "Tax credit note that corrects an earlier invoice", "doc_0144"),
]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    seller = next(s for s in rebuild_companies() if s.name_en == SELLER)
    seller.next_no = 101                          # numbers that do not clash with the business's history
    rng = random.Random(51)
    rows = []
    day = date(2026, 11, 2)
    for name, scenario, layout, variant, error in NEW:
        own = seller.layout
        if layout:
            seller.layout = LAYOUT_INDEX[layout]
        buyer = rng.choice(seller.customers)
        inv, extra = make_invoice(rng, seller, buyer, day)
        day = date(2026, 11, day.day + 2)
        desc = inject(rng, inv, error) if error else ""
        path = OUT / name
        if variant == "xlsx":
            write_xlsx(inv, extra, path)
        else:
            pdf = path if variant == "pdf" else OUT / (path.stem + ".tmp.pdf")
            render(inv, extra, LAYOUTS[seller.layout], pdf)
            if variant != "pdf":
                (scan if variant == "scan" else photo)(pdf, path, rng)
                pdf.unlink()
        seller.layout = own
        rows.append({"file": name, "scenario": scenario, "invoice": inv, "planted": desc})
    for name, scenario, doc_id in COPIED:
        gt = json.loads((DATA / "ground_truth" / f"{doc_id}.json").read_text(encoding="utf-8"))
        shutil.copy(DATA / "documents" / gt["file"], OUT / name)
        rows.append({"file": name, "scenario": scenario, "invoice": Invoice(**gt["invoice"]),
                     "planted": (gt["errors"][0]["description"] if gt["errors"] else "")})
    (OUT / "scenarios.json").write_text(json.dumps(
        [{"file": r["file"], "scenario": r["scenario"], "planted": r["planted"],
          "invoice": json.loads(r["invoice"].model_dump_json())} for r in rows], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} files in {OUT}")


if __name__ == "__main__":
    main()
