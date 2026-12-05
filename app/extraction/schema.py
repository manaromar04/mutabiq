"""The structure the AI model is asked to return for every invoice.

The model must copy values exactly as printed (not correct them), so that
Mutabiq's checks can find mistakes on the original document. Each field also
gets a confidence from 0 to 1; low-confidence fields go to human review.
"""

FIELDS = ["document_type", "invoice_number", "issue_date", "due_date", "original_invoice_number",
          "seller_name", "seller_trn", "seller_trade_license", "seller_address", "seller_city",
          "buyer_name", "buyer_trn", "buyer_address", "buyer_city",
          "currency", "total_excl_vat", "vat_amount", "total_incl_vat", "iban", "payment_terms"]

LINE_FIELDS = ["description", "quantity", "unit_price", "line_total"]

EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        **{f: {"type": "string", "nullable": True} for f in FIELDS},
        "lines": {
            "type": "array",
            "items": {"type": "object", "properties": {f: {"type": "string", "nullable": True} for f in LINE_FIELDS}},
        },
        "confidence": {
            "type": "object",
            "properties": {f: {"type": "number"} for f in FIELDS + ["lines"]},
        },
    },
    "required": ["invoice_number", "issue_date", "seller_name", "buyer_name", "total_incl_vat", "lines", "confidence"],
}

PROMPT = """You are reading a UAE tax invoice or tax credit note. It may be in English, Arabic or both,
and may use Eastern Arabic digits. Return the fields in the JSON schema.

Rules:
- Copy every value EXACTLY as printed. Do not correct mistakes, do not recalculate totals,
  do not invent missing values. If a value is not printed, return null.
- document_type: "380" for a tax invoice, "381" for a tax credit note.
- Dates as YYYY-MM-DD. Amounts as plain numbers with a dot for decimals, no currency or thousands separators.
- TRN: digits only, exactly as printed even if it has the wrong length.
- seller = the company issuing the document (From); buyer = the customer (Bill To).
  If a name is printed in both English and Arabic, return the first one printed.
- *_address: the street line only; *_city: the city or emirate name, as printed.
- lines: one entry per row of the item table, in order. line_total is the line amount BEFORE VAT
  (often labelled Amount or Net). If a row also shows VAT and a total including VAT, do not use that total.
- confidence: for each field, your confidence from 0 to 1 that the value is read correctly."""
