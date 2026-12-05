"""Keeps the extractor's saved answers in the database as well as on disk.

The free hosting has no permanent disk, so without this every restart would forget the answers and the demo
would call Gemini again for the same sample invoices. On start-up the saved answers are copied back to disk,
and the demo samples are read once in the background so that clicking them later is instant and uses no quota.
"""
from __future__ import annotations

import os
import threading
import time

from app.extraction.extractors import CACHE


def restore():
    try:
        from evaluation.remote_run import _restore_cache, _setup
        _setup()
        _STATE["saved"] = _restore_cache()
    except Exception as e:  # noqa: BLE001
        print(f"[answer-cache] restore failed: {e}", flush=True)


def save():
    try:
        from evaluation.remote_run import _sync_cache
        with _LOCK:
            _sync_cache(_STATE.setdefault("saved", set()))
    except Exception as e:  # noqa: BLE001
        print(f"[answer-cache] save failed: {e}", flush=True)


def warm_samples():
    """Reads the demo sample PDFs and images once with the configured extractor (in the background)."""
    if not os.environ.get("GEMINI_API_KEY"):
        return

    def work():
        from app.extraction.extractors import GeminiExtractor, is_cached
        from app.web.seed import SAMPLES, sample_path
        ex = GeminiExtractor(retries=1)
        from pathlib import Path
        files = [sample_path(doc_id) for doc_id, _ in SAMPLES]
        files += sorted(Path("data/presentation").glob("*"))      # the presentation set (data_generator/presentation_set.py)
        for p in files:
            doc_id = p.name
            if p.suffix.lower() not in (".pdf", ".jpg", ".jpeg", ".png"):
                continue
            for attempt in range(8):                 # the free tier allows only a few requests per minute
                if is_cached(ex, p):
                    break
                try:
                    ex.extract(p)
                    print(f"[answer-cache] warmed {doc_id} with {ex.name}", flush=True)
                except Exception as e:  # noqa: BLE001
                    msg = str(e)
                    print(f"[answer-cache] could not warm {doc_id} yet: {msg[:120]}", flush=True)
                    if "PerDay" in msg or "404" in msg:
                        break
                    time.sleep(35)
            save()
            time.sleep(15)
        save()
    threading.Thread(target=work, daemon=True).start()


_LOCK = threading.Lock()
_STATE: dict = {}
