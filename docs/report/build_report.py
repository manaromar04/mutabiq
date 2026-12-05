"""Builds the final report: the Phase One submission plus Chapters Five to Eight, new references and appendices.

    python docs/report/build_report.py <phase1.docx> <output.docx>

Run from the repository root. Text lives in docs/report/content.py; numbers that come from the evaluation
(performance, code size, test date) are read from evaluation/results and the source tree when the report is built.
"""
from __future__ import annotations

import copy
import datetime
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.shared import Inches

sys.path.insert(0, str(Path(__file__).parent))
import content as C  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
FONT = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman"/>'
FIRST_FIGURE, FIRST_TABLE = 13, 12


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def runs(text, size=24, bold=False):
    """Text with **bold** and [[placeholder]] markup to w:r elements."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|\[\[.+?\]\])", text):
        if not part:
            continue
        b, hl = bold, ""
        if part.startswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("[["):
            part, hl = "[" + part[2:-2] + "]", '<w:highlight w:val="yellow"/>'
        rpr = f'{FONT}{"<w:b/>" if b else ""}<w:color w:val="000000"/>{hl}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        out.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{esc(part)}</w:t></w:r>')
    return "".join(out)


def para(text, jc="both", after=160, size=24):
    return parse_xml(f'<w:p {W}><w:pPr><w:spacing w:after="{after}" w:before="0" w:line="276" w:lineRule="auto"/>'
                     f'<w:jc w:val="{jc}"/></w:pPr>{runs(text, size)}</w:p>')


def heading(text, level):
    size, before, after = (28, 240, 120) if level == 1 else (24, 120, 80)
    return parse_xml(f'<w:p {W}><w:pPr><w:keepNext/><w:spacing w:after="{after}" w:before="{before}" w:line="276" '
                     f'w:lineRule="auto"/><w:jc w:val="left"/><w:outlineLvl w:val="{level}"/></w:pPr>'
                     f'{runs(text, size, bold=True)}</w:p>')


def chapter(text):
    return parse_xml(f'<w:p {W}><w:pPr><w:pStyle w:val="Abd"/><w:pageBreakBefore/><w:jc w:val="center"/></w:pPr>'
                     f'<w:r><w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p>')


def bullet(label, text, num_id):
    return parse_xml(f'<w:p {W}><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="{num_id}"/></w:numPr>'
                     f'<w:spacing w:after="80" w:before="0" w:line="276" w:lineRule="auto"/><w:ind w:left="576" w:hanging="360"/>'
                     f'<w:jc w:val="both"/></w:pPr>{runs("**" + label + "**" + text)}</w:p>')


def caption(kind, number, text, above):
    rpr = f'<w:rPr>{FONT}<w:b/><w:i w:val="0"/><w:color w:val="000000"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
    spacing = '<w:keepNext/><w:spacing w:after="80" w:before="160"' if above else '<w:spacing w:after="200" w:before="80"'
    return parse_xml(
        f'<w:p {W}><w:pPr><w:pStyle w:val="Caption"/>{spacing} w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>'
        f'<w:r>{rpr}<w:t xml:space="preserve">{kind} </w:t></w:r>'
        f'<w:r>{rpr}<w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r>{rpr}<w:instrText xml:space="preserve"> SEQ {kind} \\* ARABIC </w:instrText></w:r>'
        f'<w:r>{rpr}<w:fldChar w:fldCharType="separate"/></w:r>'
        f'<w:r>{rpr}<w:t>{number}</w:t></w:r>'
        f'<w:r>{rpr}<w:fldChar w:fldCharType="end"/></w:r>'
        f'<w:r>{rpr}<w:t xml:space="preserve">: {esc(text)}</w:t></w:r></w:p>')


def cell(text, width, header=False):
    shade = '<w:shd w:val="clear" w:color="auto" w:fill="D9D9D9"/>' if header else ""
    return (f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{width}"/>{shade}</w:tcPr><w:p><w:pPr>'
            f'<w:spacing w:after="0" w:before="0" w:line="240" w:lineRule="auto"/><w:jc w:val="left"/></w:pPr>'
            f'{runs(text, 20, bold=header)}</w:p></w:tc>')


def table(headers, rows, widths_in):
    widths = [int(w * 1440) for w in widths_in]
    border = "".join(f'<w:{b} w:val="single" w:sz="4" w:color="808080"/>' for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    xml = (f'<w:tbl {W}><w:tblPr><w:tblW w:type="auto" w:w="0"/><w:jc w:val="center"/><w:tblBorders>{border}</w:tblBorders>'
           f'<w:tblLayout w:type="fixed"/><w:tblLook w:firstColumn="1" w:firstRow="1" w:lastColumn="0" w:lastRow="0" '
           f'w:noHBand="0" w:noVBand="1" w:val="04A0"/></w:tblPr><w:tblGrid>'
           + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>'
           + '<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' + "".join(cell(h, w, True) for h, w in zip(headers, widths)) + '</w:tr>'
           + "".join('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(cell(str(c), w) for c, w in zip(r, widths)) + '</w:tr>'
                     for r in rows)
           + '</w:tbl>')
    return parse_xml(xml)


def spacer():
    return parse_xml(f'<w:p {W}><w:pPr><w:spacing w:after="120" w:before="0"/></w:pPr></w:p>')


# ------------------------------------------------------------------ numbers from the project
def project_values() -> dict:
    perf = json.loads(Path("evaluation/results/performance.json").read_text())
    ocr = json.loads(Path("evaluation/results/extraction_summary_tesseract.json").read_text())

    def lines(*globs):
        return sum(len(p.read_text(encoding="utf-8").splitlines()) for g in globs for p in Path(".").glob(g))

    v = {"core": lines("app/*.py", "app/mapping/*.py"), "extraction": lines("app/extraction/*.py"),
         "validation": lines("app/validation/*.py"), "web": lines("app/web/*.py"), "generator": lines("data_generator/*.py"),
         "evaluation": lines("evaluation/*.py"), "tests": lines("tests/*.py"),
         "ocr_ms": f'{ocr["mean_seconds_per_document"] * 1000:.0f}',
         "test_date": datetime.date.today().strftime("%B %-d, %Y")}
    v.update(gemini_values())
    for key, name in (("xlsx", "spreadsheet_read"), ("map", "xml_mapping"), ("val", "official_validation"),
                      ("uae", "uae_checks"), ("an", "anomaly_detection")):
        for stat in ("mean", "p95", "max"):
            v[f"{key}_{stat}"] = f'{perf[name][stat + "_ms"]:.1f}'
    return v


def pct(x):
    return f"{x * 100:.1f}%"


def gemini_values() -> dict:
    """Extraction and time-saving numbers; highlighted placeholders while the Gemini run is missing."""
    res = Path("evaluation/results")
    g, k, kt = (res / "extraction_summary_gemini.json", res / "time_klm_gemini.json", res / "time_klm_tesseract.json")
    if not g.exists() or not k.exists():
        keys = ("g_pdf g_scan g_en g_bi g_ar g_full g_docs g_sec g_ms g_note a_pdf a_scan a_full g_model o3_verdict o3_verb o3_reach o3_status o6_fields "
                "o6_chars o6_man_min o6_fix o6_vs_target o6_verdict o6_status").split()
        keys += [f"{p}_{x}" for p in ("o6", "o6_pdf", "o6_scan", "o6_ar", "o6t") for x in ("n", "man", "mut", "red")]
        return {k: "[[pending]]" for k in keys}
    g, k, kt = json.loads(g.read_text()), json.loads(k.read_text()), json.loads(kt.read_text())
    pdf, scan = g["field_accuracy_digital_pdf_O3"], g["field_accuracy_scanned_O3"]
    n_files = g["documents"] - 25
    met = (pdf >= 0.90) + (scan >= 0.80)
    langs = {"English": g["by_language"]["en"], "bilingual": g["by_language"]["bi"], "Arabic": g["by_language"]["ar"]}
    low = min(langs, key=langs.get)
    lr = g.get("line_total_rule", g)
    worst = min(((f, a) for f, a in g["by_field"].items() if f not in ("line_count", "document_type")), key=lambda x: x[1])
    v = {"g_pdf": pct(pdf), "g_scan": pct(scan), "g_en": pct(langs["English"]), "g_bi": pct(langs["bilingual"]),
         "g_ar": pct(langs["Arabic"]), "g_full": pct(g["documents_fully_correct"]), "g_docs": str(n_files),
         "g_sec": f'{g["mean_seconds_per_api_call"]:.1f}',
         "g_ms": f'{g["mean_seconds_per_api_call"] * 1000:.0f}',
         "g_note": (f"The model was {g['model']}, used through the free tier of the Gemini API. Most of its mistakes "
                    f"came from one cause: on the four layouts that print both the net amount and a total including VAT on "
                    f"every line, it returned the total including VAT as the line total, so line totals were right only "
                    f"{pct(g['by_field']['line_total'])} of the time, while quantities were {pct(g['by_field']['quantity'])} and "
                    f"unit prices {pct(g['by_field']['unit_price'])} correct. A rule was then added that recognises a line total "
                    f"equal to the net amount plus 5% and uses the net amount instead, and with this rule the accuracy becomes "
                    f"{pct(lr['field_accuracy_digital_pdf_O3'])} on digital PDFs and {pct(lr['field_accuracy_scanned_O3'])} on "
                    f"scans. The weakest group was {low} documents at {pct(langs[low])}."),
         "a_pdf": pct(lr["field_accuracy_digital_pdf_O3"]), "a_scan": pct(lr["field_accuracy_scanned_O3"]),
         "a_full": pct(lr["documents_fully_correct"]), "g_model": g["model"],
         "o3_verdict": ["not achieved", "partly achieved", "achieved"][met],
         "o3_verb": ["did not meet", "partly met", "met"][met],
         "o3_reach": ["fell short of", "came close to", "reached"][met],
         "o3_status": ["Not achieved", "Partly achieved", "Achieved"][met]}
    def put(prefix, s):
        v.update({f"{prefix}_n": str(s["documents"]), f"{prefix}_man": f'{s["manual_mean_s"]:.0f}',
                  f"{prefix}_mut": f'{s["mutabiq_mean_s"]:.0f}', f"{prefix}_red": pct(s["reduction"])})
    put("o6", k["all"]); put("o6_pdf", k["digital_pdf"]); put("o6_scan", k["scanned_and_photo"]); put("o6_ar", k["by_language"]["ar"])
    put("o6t", kt["all"])
    red = k["all"]["reduction"]
    v.update({"o6_fields": f'{k["mean_fields_per_invoice"]:.0f}', "o6_chars": f'{k["mean_characters_per_invoice"]:.0f}',
              "o6_man_min": f'{k["all"]["manual_mean_s"] / 60:.1f}', "o6_fix": f'{k["mean_fields_to_fix"]:.1f}',
              "o6_vs_target": "is above" if red >= 0.5 else "is below",
              "o6_verdict": "achieved, on this estimate" if red >= 0.5 else "not achieved on this estimate",
              "o6_status": "Achieved (estimate)" if red >= 0.5 else "Not achieved (estimate)"})
    return v


def fill(text, values, labels):
    for k, val in values.items():
        text = text.replace("{" + k + "}", str(val))
    return re.sub(r"\{(fig|tab):(\w+)\}", lambda m: ("Figure " if m.group(1) == "fig" else "Table ") + str(labels[m.group(0)[1:-1]]), text)


def number_labels(blocks):
    labels, f, t = {}, FIRST_FIGURE, FIRST_TABLE
    for b in blocks:
        if b[0] == "fig":
            labels[f"fig:{b[4]}"] = f
            f += 1
        elif b[0].startswith("table"):
            labels[f"tab:{b[0].split(':')[1]}" if ":" in b[0] else f"tab:_{t}"] = t
            t += 1
    return labels


# ------------------------------------------------------------------ build
def render(doc, blocks, values, labels, bullet_num, test_lines, counters=None):
    """Turns blocks into document elements (in order). counters carries figure and table numbers across calls."""
    counters = counters if counters is not None else {"f": FIRST_FIGURE, "t": FIRST_TABLE}
    els, f, t = [], counters["f"], counters["t"]
    for b in blocks:
        kind = b[0]
        if kind == "chapter":
            els.append(chapter(b[1]))
        elif kind in ("h2", "h3"):
            els.append(heading(fill(b[1], values, labels), 1 if kind == "h2" else 2))
        elif kind == "p":
            els.append(para(fill(b[1], values, labels)))
        elif kind == "bullets":
            els += [bullet(fill(lbl, values, labels), fill(txt, values, labels), bullet_num) for lbl, txt in b[1]]
            els[-1].find(qn("w:pPr")).find(qn("w:spacing")).set(qn("w:after"), "160")
        elif kind == "fig":
            _, path, width, cap, _key = b
            tmp = doc.add_paragraph()           # let python-docx embed the image, then move the paragraph
            tmp.add_run().add_picture(path, width=Inches(width))
            p = tmp._p
            p.getparent().remove(p)
            p.insert(0, parse_xml(f'<w:pPr {W}><w:keepNext/><w:spacing w:after="0" w:before="120" w:line="240" '
                                  f'w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>'))
            els += [p, caption("Figure", f, cap, above=False)]
            f += 1
        elif kind.startswith("table"):
            _, cap, headers, rows, widths = b
            rows = [[fill(str(c), values, labels) for c in r] for r in rows]
            els += [caption("Table", t, cap, above=True), table(headers, rows, widths), spacer()]
            t += 1
        elif kind == "testlist":
            for line in test_lines:
                els.append(para(line, jc="left", after=0, size=18))
    counters["f"], counters["t"] = f, t
    return els


def phase1_edits(doc):
    """Edits made to the submitted Phase One report (cover, programme, supervisor), applied to the source file."""
    P = doc.paragraphs
    for p in P[:30]:
        for r in p.runs:
            new = (r.text.replace("Information Technology (BSIT)", "Information Systems (BSIS)")
                   .replace("Program Name: XXXXXX", f"Program Name: {C.PROGRAMME}"))
            if new != r.text:          # setting text on a run removes any picture in it (the logo)
                r.text = new
        if p.text == "Student Name, ID":     # template placeholder line, removed as in the submitted Phase One
            p._p.getparent().remove(p._p)
        elif p.text.strip() == "Manar Nabeeh Yousef Omar, 202311439":
            for r in p.runs:
                r.text = r.text.replace("\t", "")
        elif p.text.startswith("[Dr.") and "XXXXX" in p.text:
            p.runs[0].text = C.SUPERVISOR
            for r in p.runs[1:]:
                r.text = ""
    for p in doc.paragraphs:
        if "IT/IS/Cybersecurity" in p.text:        # the course named in the declaration form
            red = [r for r in p.runs if r.font.color is not None and r.font.color.type is not None and str(r.font.color.rgb) == "EE0000"]
            red[0].text = "IS Project"
            red[0].font.color.rgb = None
            for r in red[1:]:
                r.text = ""
        for r in p.runs:
            if "[Dr. Name]" in r.text:
                r.text = (r.text.replace("[Dr. Name]", C.SUPERVISOR)
                          .replace("provided during the planning of this project", "provided throughout this project"))
            if r.text.startswith("Analysing this process"):
                r.text = r.text.replace("Analysing", "Analyzing", 1)


# ------------------------------------------------------------------ contents and lists
def _bookmark(p, name, ids=[9000]):
    ids[0] += 1
    start = parse_xml(f'<w:bookmarkStart {W} w:id="{ids[0]}" w:name="{name}"/>')
    end = parse_xml(f'<w:bookmarkEnd {W} w:id="{ids[0]}"/>')
    ppr = p.find(qn("w:pPr"))
    (ppr.addnext(start) if ppr is not None else p.insert(0, start))
    p.append(end)


def _entry(style, text, bm, page, prefix="", suffix=""):
    r = lambda inner: f"<w:r><w:rPr><w:noProof/></w:rPr>{inner}</w:r>"  # noqa: E731
    return parse_xml(
        f'<w:p {W}><w:pPr><w:pStyle w:val="{style}"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs>'
        f'<w:rPr><w:noProof/></w:rPr></w:pPr>{prefix}<w:hyperlink w:anchor="{bm}" w:history="1">'
        + r(f'<w:t xml:space="preserve">{esc(text)}</w:t>') + r("<w:tab/>") + r('<w:fldChar w:fldCharType="begin"/>')
        + r(f'<w:instrText xml:space="preserve"> PAGEREF {bm} \\h </w:instrText>') + r('<w:fldChar w:fldCharType="separate"/>')
        + r(f"<w:t>{page}</w:t>") + r('<w:fldChar w:fldCharType="end"/>') + f"</w:hyperlink>{suffix}</w:p>")


def list_entries(doc):
    """(kind, level, text, paragraph) for the contents (from the Acknowledgment on) and the figure and table lists."""
    out, started = [], False
    for p in doc.paragraphs:
        t = p.text.strip()
        if t == "Acknowledgment" and p.style.name == "Abd":
            started = True
        if not started or not t:
            continue
        if p.style.name == "Abd" or t == "References":
            out.append(("toc", 1, t, p))
        elif '<w:outlineLvl w:val="1"/>' in p._p.xml:
            out.append(("toc", 2, t, p))
        elif p.style.name == "Caption" and re.match(r"^(Figure|Table) \d+:", t):
            out.append(("fig" if t.startswith("Figure") else "tab", 1, t, p))
    return out


def write_lists(doc, pages):
    entries = list_entries(doc)
    for n, (kind, lvl, text, p) in enumerate(entries):
        _bookmark(p._p, f"_TocM{n:03d}")
    body = doc.element.body
    begin = '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
    sep = '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
    end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'

    # table of contents: the content control that Word created
    sdt = next(x for x in body.iter(qn("w:sdt"))
               if any("TOC \\o" in (t.text or "") for t in x.iter(qn("w:instrText"))))
    content = sdt.find(qn("w:sdtContent"))
    for child in list(content)[1:]:          # keep the "Contents" title
        content.remove(child)
    toc = [(n, e) for n, e in enumerate(entries) if e[0] == "toc"]
    for i, (n, (_, lvl, text, _)) in enumerate(toc):
        pre = (begin + '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-3" \\h \\z \\u </w:instrText></w:r>' + sep) if i == 0 else ""
        content.append(_entry(f"TOC{lvl}", text, f"_TocM{n:03d}", pages.get(n, "0"), pre, end if i == len(toc) - 1 else ""))

    # lists of figures and tables: the fields that follow the "Table of Figures" and "Table of Tables" headings
    for kind, label in (("fig", "Figure"), ("tab", "Table")):
        paras = list(body.iter(qn("w:p")))
        start = next(x for x in paras if f'TOC \\h \\z \\c "{label}"' in "".join(t.text or "" for t in x.iter(qn("w:instrText"))))
        i0 = paras.index(start)
        stop = next(x for x in paras[i0 + 1:] if any(f.get(qn("w:fldCharType")) == "end" for f in x.iter(qn("w:fldChar")))
                    and not any(t for t in x.iter(qn("w:instrText"))))
        for x in paras[i0 + 1:paras.index(stop)]:
            x.getparent().remove(x)
        items = [(n, e) for n, e in enumerate(entries) if e[0] == kind]
        new = [_entry("TableofFigures", text, f"_TocM{n:03d}", pages.get(n, "0"),
                      (begin + f'<w:r><w:instrText xml:space="preserve"> TOC \\h \\z \\c "{label}" </w:instrText></w:r>' + sep)
                      if j == 0 else "") for j, (n, (_, _, text, _)) in enumerate(items)]
        start.addprevious(new[0])
        start.getparent().remove(start)
        anchor = new[0]
        for x in new[1:]:
            anchor.addnext(x)
            anchor = x
    return entries


def find_pages(docx_path) -> dict:
    """Renders the document and finds the page of every contents and list entry (pages are numbered from the cover)."""
    import subprocess
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(docx_path)],
                   check=True, capture_output=True)
    pdf = next(tmp.glob("*.pdf"))
    from pypdf import PdfReader
    n_pages = len(PdfReader(str(pdf)).pages)
    texts = []
    for i in range(1, n_pages + 1):
        t = subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), str(pdf), "-"], capture_output=True, text=True).stdout
        texts.append([re.sub(r"\s+", " ", line).strip() for line in t.splitlines()])
    norm = lambda x: re.sub(r"\s+", " ", x).strip()[:45]  # noqa: E731
    entries = list_entries(Document(docx_path))
    body_start = next(i for i, lines in enumerate(texts) if "Chapter One: Introduction" in lines)
    pages, ptr = {}, {"toc": 1, "fig": body_start, "tab": body_start}
    for n, (kind, lvl, text, _) in enumerate(entries):
        key = norm(text)
        if kind == "toc" and text.startswith("Chapter One"):
            ptr["toc"] = body_start
        for i in range(ptr[kind], n_pages):
            if any((line.startswith(key) or (len(line) >= 15 and key.startswith(line))) and "...." not in line
                   for line in texts[i]):
                pages[n] = str(i + 1)
                ptr[kind] = i
                break
    missing = [entries[n][2] for n in range(len(entries)) if n not in pages]
    if missing:
        print("page not found for:", missing)
    return pages


def tidy_front_matter(doc):
    """Front-matter pages used empty lines and manual page breaks to push the next heading to a new page, which leaves
    a blank page when a page fills up. The empty lines are removed and the next heading starts on a new page instead."""
    for first, nxt in (("Acknowledgment", "Abstract"), ("List of Abbreviation", "Table of Contents")):
        P = doc.paragraphs
        a = next(i for i, p in enumerate(P) if p.text.strip() == first)
        b = next(i for i, p in enumerate(P) if p.text.strip() == nxt and i > a)
        for p in P[a + 1:b]:
            x = p._p.xml
            if not p.text.strip() and "w:drawing" not in x and "w:sectPr" not in x:
                p._p.getparent().remove(p._p)
        ppr = P[b]._p.get_or_add_pPr()
        if ppr.find(qn("w:pageBreakBefore")) is None:
            style = ppr.find(qn("w:pStyle"))
            pb = parse_xml(f'<w:pageBreakBefore {W}/>')
            if style is not None:
                style.addnext(pb)
            else:
                ppr.insert(0, pb)


def main(src, out, pages=None):
    if pages is None:                       # first build to measure where everything lands, then the real one
        main(src, out, pages={})
        return main(src, out, pages=find_pages(out))
    doc = Document(src)
    body = doc.element.body
    phase1_edits(doc)
    tidy_front_matter(doc)
    values = project_values()
    P = doc.paragraphs
    find = lambda start: next(p for p in P if p.text.startswith(start))  # noqa: E731

    # abstract and acknowledgement
    ab = find("From 1 July 2027, UAE businesses")
    ab._p.addnext(para(fill(C.ABSTRACT, values, {})))
    ab._p.getparent().remove(ab._p)
    ack = find("Disclosure of generative AI use")
    ack._p.addnext(para(C.ACK_AI))
    ack._p.getparent().remove(ack._p)

    # list of abbreviations: add new terms in alphabetical order
    new_abbr = ["CSV: Comma-Separated Values.", "HS: Harmonized System (goods classification code).",
                "HTTPS: Hypertext Transfer Protocol Secure.", "IBAN: International Bank Account Number.",
                "JSON: JavaScript Object Notation.", "ORM: Object-Relational Mapping.",
                "OWASP: Open Worldwide Application Security Project.", "SaaS: Software as a Service.",
                "SQL: Structured Query Language.", "TLS: Transport Layer Security."]
    abbr = [p for p in P if re.match(r"^[A-Za-z0-9 ]{2,10}: [A-Z]", p.text) and p.text.endswith(".") and len(p.text) < 90]
    abbr = [p for p in abbr if P.index(p) < P.index(find("Table of Contents"))]
    for item in new_abbr:
        after = None
        for p in abbr:
            if p.text.split(":")[0].upper() < item.split(":")[0].upper():
                after = p
        el = copy.deepcopy(after._p)
        ts = el.findall(".//" + qn("w:t"))
        short, long_ = item.split(":", 1)
        if len(ts) >= 2:               # bold abbreviation, then the plain description, like the existing entries
            ts[0].text, ts[1].text = short + ": ", long_.strip()
            ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        else:
            ts[0].text = item
        for x in ts[2:]:
            x.text = ""
        after._p.addnext(el)
        new = next(q for q in doc.paragraphs if q._p is el)
        abbr.insert(abbr.index(after) + 1, new)

    # note in 4.3 pointing to the implementation
    find("Keeping the rule assets as files")._p.addnext(para(C.CH4_ARCH_NOTE))

    # numbering id used by existing bullet lists ("No structured data: ...")
    bp = find("No structured data")
    bullet_num = bp._p.find(qn("w:pPr")).find(qn("w:numPr")).find(qn("w:numId")).get(qn("w:val"))

    blocks = C.CH5 + C.CH6 + C.CH7 + C.CH8
    labels = number_labels(blocks + C.APPENDICES)
    refs_heading = next(p for p in doc.paragraphs if p.text.strip() == "References")
    counters = {"f": FIRST_FIGURE, "t": FIRST_TABLE}
    for el in render(doc, blocks, values, labels, bullet_num, [], counters):
        refs_heading._p.addprevious(el)

    # references [24] onwards, copied from the format of the last Phase One reference
    refs = [p for p in doc.paragraphs if re.match(r"^\[\d+\]", p.text)]
    last = refs[-1]
    n = int(re.match(r"^\[(\d+)\]", last.text).group(1))
    anchor = last._p
    for i, ref in enumerate(C.NEW_REFS, start=n + 1):
        el = copy.deepcopy(last._p)
        ts = el.findall(".//" + qn("w:t"))
        ts[0].text = f"[{i}]"
        ts[1].text = ref
        for x in ts[2:]:
            x.text = ""
        anchor.addnext(el)
        anchor = el

    # appendices at the end of the body (before the final section properties)
    test_lines = [re.sub(r"^tests/", "", l.strip()) for l in Path("evaluation/results/test_report.txt").read_text().splitlines() if "::" in l]
    sect = body.find(qn("w:sectPr"))
    for el in render(doc, C.APPENDICES, values, labels, bullet_num, test_lines, counters):
        sect.addprevious(el)

    # contents, list of figures and list of tables are written out with their page numbers
    write_lists(doc, pages or {})
    settings = doc.settings.element
    for u in settings.findall(qn("w:updateFields")):
        settings.remove(u)

    doc.save(out)
    left = [m for m in re.findall(r"\{[a-z_0-9:]+\}", "".join(p.text for p in Document(out).paragraphs))]
    print("saved", out, "| unfilled:", left or "none")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
