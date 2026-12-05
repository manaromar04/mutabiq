"""Extractors: read a document and return the raw fields in the EXTRACTION_SCHEMA shape.

- SpreadsheetExtractor: Excel/CSV invoices are already structured, so they are read directly.
- GeminiExtractor / ClaudeExtractor: send the PDF or image to a multimodal LLM with the schema.
- TesseractExtractor: OCR + simple patterns. The free fallback and the baseline in the evaluation.

LLM answers are cached on disk by file hash, so re-running the evaluation costs nothing.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
from pathlib import Path

from app.extraction.normalise import western_digits
from app.extraction.schema import EXTRACTION_SCHEMA, FIELDS, PROMPT

CACHE = Path(os.environ.get("MUTABIQ_CACHE", ".cache/extraction"))
MIME = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def _cached(name: str, path: Path, fn):
    key = hashlib.sha256(path.read_bytes()).hexdigest()[:24]
    f = CACHE / name / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    out = fn()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def is_cached(extractor, path: Path) -> bool:
    key = hashlib.sha256(path.read_bytes()).hexdigest()[:24]
    return (CACHE / extractor.name.replace(":", "_") / f"{key}.json").exists()


# ------------------------------------------------------------------ spreadsheets
class SpreadsheetExtractor:
    name = "spreadsheet"
    LABELS = {"invoice no.": "invoice_number", "date": "issue_date", "due date": "due_date", "seller": "seller_name",
              "seller trn": "seller_trn", "customer": "buyer_name", "customer trn": "buyer_trn",
              "total excl. vat": "total_excl_vat", "vat 5%": "vat_amount", "total incl. vat": "total_incl_vat"}

    def extract(self, path: Path) -> dict:
        from openpyxl import load_workbook
        ws = load_workbook(path, data_only=True).active
        out = {f: None for f in FIELDS}
        out["lines"], out["confidence"] = [], {}
        title = str(ws["A1"].value or "").upper()
        out["document_type"] = "381" if "CREDIT" in title else "380"
        in_lines = False
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else c for c in row]
            if not any(str(c).strip() for c in cells):
                in_lines = False
                continue
            a = str(cells[0]).strip().lower()
            if a == "#":
                in_lines = True
                continue
            if in_lines and str(cells[0]).strip().isdigit():
                out["lines"].append({"description": str(cells[1]), "quantity": str(cells[2]),
                                     "unit_price": str(cells[3]), "line_total": str(cells[4])})
                continue
            if a in self.LABELS:
                out[self.LABELS[a]] = str(cells[1])
            if a == "customer address" and cells[1]:
                parts = [p.strip() for p in str(cells[1]).rsplit(",", 1)]
                out["buyer_address"], out["buyer_city"] = (parts + [None])[:2]
            d = str(cells[3]).strip().lower() if len(cells) > 3 else ""
            if d in self.LABELS:
                out[self.LABELS[d]] = str(cells[4])
        for k in ("issue_date", "due_date"):
            if out[k]:
                p = out[k].split("/")
                out[k] = f"{p[2]}-{p[1]}-{p[0]}" if len(p) == 3 else out[k]
        out["confidence"] = {f: 1.0 for f in FIELDS + ["lines"]}
        return out


# ------------------------------------------------------------------ Gemini
class GeminiExtractor:
    def __init__(self, model: str | None = None, retries: int | None = None):
        self.model = model or os.environ.get("MUTABIQ_GEMINI_MODEL", "gemini-3.8-flash")
        self.name = f"gemini:{self.model}"
        self.retries = retries if retries is not None else int(os.environ.get("MUTABIQ_GEMINI_RETRIES", "3"))

    def extract(self, path: Path) -> dict:
        return _cached(self.name.replace(":", "_"), path, lambda: self._call(path))

    def _call(self, path: Path) -> dict:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        part = types.Part.from_bytes(data=path.read_bytes(), mime_type=MIME[path.suffix.lower()])
        for attempt in range(self.retries):
            try:
                r = client.models.generate_content(
                    model=self.model, contents=[part, PROMPT],
                    config=types.GenerateContentConfig(response_mime_type="application/json",
                                                       response_schema=EXTRACTION_SCHEMA, temperature=0))
                return json.loads(r.text)
            except Exception:  # rate limits on the free tier: wait and retry
                if attempt == self.retries - 1:
                    raise
                time.sleep(min(60, 5 * 2 ** attempt))


# ------------------------------------------------------------------ Claude
class ClaudeExtractor:
    def __init__(self, model: str | None = None):
        self.model = model or os.environ.get("MUTABIQ_CLAUDE_MODEL", "claude-haiku-5-5")
        self.name = f"claude:{self.model}"

    def extract(self, path: Path) -> dict:
        return _cached(self.name.replace(":", "_"), path, lambda: self._call(path))

    def _call(self, path: Path) -> dict:
        import anthropic
        client = anthropic.Anthropic()
        data = base64.standard_b64encode(path.read_bytes()).decode()
        mime = MIME[path.suffix.lower()]
        block = ({"type": "document", "source": {"type": "base64", "media_type": mime, "data": data}} if mime == "application/pdf"
                 else {"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
        tool = {"name": "record_invoice", "description": "Record the invoice fields", "input_schema": _to_json_schema(EXTRACTION_SCHEMA)}
        r = client.messages.create(model=self.model, max_tokens=4000, tools=[tool], tool_choice={"type": "tool", "name": "record_invoice"},
                                   messages=[{"role": "user", "content": [block, {"type": "text", "text": PROMPT}]}])
        return next(b.input for b in r.content if b.type == "tool_use")


def _to_json_schema(s):
    if isinstance(s, dict):
        s = {k: _to_json_schema(v) for k, v in s.items() if k != "nullable"}
        if s.get("type") == "string":
            s["type"] = ["string", "null"]
    return s


# ------------------------------------------------------------------ Tesseract baseline
class TesseractExtractor:
    """OCR then simple patterns. Deliberately simple: it is the 'before AI' baseline."""
    name = "tesseract"

    def extract(self, path: Path) -> dict:
        return _cached("tesseract", path, lambda: self._call(path))

    def _call(self, path: Path) -> dict:
        import pytesseract
        from pdf2image import convert_from_path
        from PIL import Image
        img = convert_from_path(str(path), dpi=200)[0] if path.suffix.lower() == ".pdf" else Image.open(path)
        text = western_digits(pytesseract.image_to_string(img, lang="eng+ara"))
        out = {f: None for f in FIELDS}
        out["lines"] = []
        trns = re.findall(r"(?<!\d)1\d{12,14}(?!\d)", text.replace(" ", ""))
        out["seller_trn"] = trns[0] if trns else None
        out["buyer_trn"] = trns[1] if len(trns) > 1 else None
        m = re.search(r"(?:Invoice|Credit Note)\s*No\.?\s*[:/]?\s*.*?:?\s*([A-Z0-9][A-Z0-9/\-]{2,})", text, re.I)
        out["invoice_number"] = m.group(1) if m else None
        dates = re.findall(r"\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{1,2} [A-Z][a-z]+ \d{4})\b", text)
        out["issue_date"] = dates[0] if dates else None
        out["due_date"] = dates[1] if len(dates) > 1 else None
        amounts = [a for a in re.findall(r"(\d[\d,]*\.\d{2})", text)]
        if len(amounts) >= 3:
            out["total_excl_vat"], out["vat_amount"], out["total_incl_vat"] = amounts[-3:]
        out["document_type"] = "381" if re.search(r"credit note|إشعار دائن", text, re.I) else "380"
        out["confidence"] = {f: 0.5 for f in FIELDS + ["lines"]}
        out["_ocr_text"] = text[:4000]
        return out


def extractor_for(path: Path, llm: str = "gemini"):
    if path.suffix.lower() in (".xlsx", ".csv"):
        return SpreadsheetExtractor()
    return {"gemini": GeminiExtractor, "claude": ClaudeExtractor, "tesseract": TesseractExtractor}[llm]()
