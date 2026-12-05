"""The Mutabiq pipeline: one document in, a checked invoice (and XML when valid) out.

ingest -> extract -> normalise/build -> apply business profile -> map to PINT AE XML
       -> official validation + UAE checks -> anomaly detection -> decide: approved or review
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from app.anomaly import Anomaly, History, detect
from app.extraction.build import build_invoice, low_confidence
from app.extraction.extractors import extractor_for
from app.mapping.ubl import to_ubl
from app.models import Invoice
from app.profile import apply_profile
from app.validation.schematron import RuleResult, validate_xml
from app.validation.uae_checks import CheckResult, run_checks


@dataclass
class Outcome:
    invoice: Invoice
    xml: bytes
    official: list[RuleResult]
    uae: list[CheckResult]
    anomalies: list[Anomaly]
    confidence: dict
    low_confidence: list[str]
    filled_from_profile: list[str]
    extractor: str
    raw: dict = field(default_factory=dict)

    @property
    def fatal(self) -> bool:
        return any(r.severity == "fatal" for r in self.official) or any(r.severity == "fatal" for r in self.uae)

    @property
    def status(self) -> str:
        if self.fatal or self.anomalies or self.low_confidence:
            return "needs_review"
        return "approved"


def check_invoice(inv: Invoice, profile: dict, partners: dict, history: History, today: date | None = None):
    filled = apply_profile(inv, profile)
    xml = to_ubl(inv)
    official = validate_xml(xml)
    uae = run_checks(inv, {"profile": profile, "partners": partners, "today": today})
    anomalies = detect(history, inv)
    return xml, official, uae, anomalies, filled


def process(path: Path, profile: dict, partners: dict, history: History, llm: str = "gemini",
            today: date | None = None) -> Outcome:
    ex = extractor_for(path, llm)
    try:
        raw = ex.extract(path)
    except Exception:  # noqa: BLE001  the LLM is unavailable (quota, network): fall back to OCR and let a person review
        if ex.name in ("spreadsheet", "tesseract"):
            raise
        from app.extraction.extractors import TesseractExtractor
        ex = TesseractExtractor()
        raw = ex.extract(path)
    inv, conf = build_invoice(raw, profile, partners)
    xml, official, uae, anomalies, filled = check_invoice(inv, profile, partners, history, today)
    return Outcome(inv, xml, official, uae, anomalies, conf, low_confidence(conf), filled, ex.name, raw)
