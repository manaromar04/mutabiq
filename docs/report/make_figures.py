"""Charts for Chapter Six, drawn from evaluation/results. Run from the repository root:

    python docs/report/make_figures.py

When extraction_summary_gemini.json exists, the extraction chart shows Gemini next to the OCR baseline.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = Path("evaluation/results")
OUT = Path("docs/report/figures")
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#9c9c9c"   # categorical slots 1 and 2, neutral
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bbbbbb",
                     "xtick.color": "#666666", "ytick.color": "#191919"})


def tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color="#eeeeee")
    ax.set_axisbelow(True)


def detection():
    d = json.loads((RES / "detection_summary.json").read_text())
    names = {"buyer_trn_short": "Buyer TRN 14 digits", "vat_miscalculated": "VAT miscalculated",
             "line_total_wrong": "Line total wrong", "buyer_trn_missing": "Buyer TRN missing",
             "due_before_issue": "Due date before issue date", "buyer_trn_bad_format": "Buyer TRN wrong format",
             "total_mismatch": "Total does not add up", "unusual_amount": "Unusually large amount",
             "duplicate_invoice": "Duplicate upload"}
    items = sorted(((names[k], *map(int, v.split("/"))) for k, v in d["caught_by_type"].items()),
                   key=lambda x: (x[1] / x[2], x[0]))
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=200)
    for i, (n, a, b) in enumerate(items):
        ax.barh(i, a / b * 100, color=BLUE, height=0.55)
        ax.text(a / b * 100 + 1.5, i, f"{a}/{b}", va="center", fontsize=9)
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels([n for n, _, _ in items])
    ax.set_xlim(0, 112)
    ax.set_xlabel("Planted errors caught (%)")
    tidy(ax)
    plt.tight_layout()
    plt.savefig(OUT / "fig_detection_by_type.png")
    plt.close()


def extraction():
    runs = [("Tesseract OCR baseline", json.loads((RES / "extraction_summary_tesseract.json").read_text()), BLUE)]
    g = RES / "extraction_summary_gemini.json"
    if g.exists():
        runs.append(("Gemini", json.loads(g.read_text()), ORANGE))
    cats = [("Digital PDF", "by_variant", "pdf"), ("Scanned", "by_variant", "scan"), ("Phone photo", "by_variant", "photo"),
            None, ("English", "by_language", "en"), ("Bilingual", "by_language", "bi"), ("Arabic", "by_language", "ar")]
    h = 0.8 / len(runs)
    fig, ax = plt.subplots(figsize=(7, 3.4 if len(runs) == 1 else 4.4), dpi=200)
    ticks, labels = [], []
    for i, c in enumerate(cats):
        if c is None:
            continue
        y = len(cats) - 1 - i
        ticks.append(y)
        labels.append(c[0])
        for j, (_, s, col) in enumerate(runs):
            v = s[c[1]][c[2]] * 100
            yy = y + (len(runs) - 1) * h / 2 - j * h
            ax.barh(yy, v, color=col, height=h * 0.9)
            ax.text(v + 1.5, yy, f"{v:.1f}%", va="center", fontsize=8.5)
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels)
    ax.axhline(3, color="#dddddd", lw=0.8)
    ax.set_xlim(0, 112)
    ax.set_xlabel("Field-level accuracy (%), PDF and image documents")
    ax.text(-0.01, 1.02, "By format", transform=ax.transAxes, ha="right", fontsize=9, color="#666666")
    ax.text(-0.01, 0.445, "By language", transform=ax.transAxes, ha="right", fontsize=9, color="#666666")
    if len(runs) > 1:
        ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in runs], [n for n, _, _ in runs],
                  loc="lower center", bbox_to_anchor=(0.5, 1.03), ncol=2, frameon=False, fontsize=9)
    tidy(ax)
    plt.tight_layout()
    plt.savefig(OUT / "fig_extraction.png")
    plt.close()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    detection()
    extraction()
