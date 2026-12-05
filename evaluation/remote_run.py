"""Runs the extraction evaluation on the deployed server (used when the evaluation can't run elsewhere).

Started by the web app when the environment variable MUTABIQ_RUN_EVAL is set (for example to "gemini").
Every model answer is copied into the database as soon as it arrives, so if the free instance restarts the
run continues from where it stopped. The summary and per-field results are stored in the same table and
can be exported with:  SELECT name, content FROM eval_store;
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

from sqlalchemy import text

from app.web.db import engine

CACHE = Path(os.environ.get("MUTABIQ_CACHE", ".cache/extraction"))
RESULTS = Path("evaluation/results")


def _log(msg):
    print(f"[remote-eval] {msg}", flush=True)


def _setup():
    with engine.begin() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS eval_store (name VARCHAR(300) PRIMARY KEY, content TEXT, "
                       "updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))


def _put(name, content):
    with engine.begin() as c:
        c.execute(text("DELETE FROM eval_store WHERE name = :n"), {"n": name})
        c.execute(text("INSERT INTO eval_store (name, content) VALUES (:n, :c)"), {"n": name, "c": content})


def _restore_cache():
    with engine.begin() as c:
        rows = c.execute(text("SELECT name, content FROM eval_store WHERE name LIKE 'cache/%'")).all()
    for name, content in rows:
        f = CACHE / name[len("cache/"):]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
    _log(f"restored {len(rows)} cached answers")
    return {r[0] for r in rows}


def _sync_cache(saved: set):
    for f in CACHE.rglob("*.json"):
        name = "cache/" + str(f.relative_to(CACHE))
        if name not in saved:
            _put(name, f.read_text(encoding="utf-8"))
            saved.add(name)


def _pick_model():
    """Use the configured Gemini model if the key can see it, otherwise the newest Flash model available."""
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    names = [m.name.removeprefix("models/") for m in client.models.list()]
    _log(f"models visible to the key: {', '.join(sorted(n for n in names if 'gemini' in n))}")
    want = os.environ.get("MUTABIQ_GEMINI_MODEL", "gemini-3.8-flash")
    if want in names:
        return want
    flash = sorted(n for n in names if n.startswith("gemini-") and "flash" in n and "lite" not in n
                   and "image" not in n and "tts" not in n and "live" not in n and "preview" not in n and "exp" not in n)
    return flash[-1] if flash else want


def _keep_awake(stop: threading.Event):
    url = os.environ.get("RENDER_EXTERNAL_URL")
    while url and not stop.wait(240):          # free instances sleep after a while without outside requests
        try:
            urllib.request.urlopen(url + "/health", timeout=20).read()
        except Exception as e:  # noqa: BLE001
            _log(f"keep-awake failed: {e}")


def run(llm: str):
    _setup()
    with engine.begin() as c:
        done = c.execute(text("SELECT 1 FROM eval_store WHERE name = :n"), {"n": f"summary_{llm}"}).first()
    if done and not os.environ.get("MUTABIQ_RUN_EVAL_FORCE"):
        _log(f"summary_{llm} already stored; nothing to do")
        return
    stop = threading.Event()
    threading.Thread(target=_keep_awake, args=(stop,), daemon=True).start()
    try:
        if llm == "gemini":
            model = _pick_model()
            os.environ["MUTABIQ_GEMINI_MODEL"] = model
            _log(f"using model {model}")
            _put("model_gemini", model)
        saved = _restore_cache()
        syncing = threading.Event()

        def sync_loop():
            while not syncing.wait(60):
                try:
                    _sync_cache(saved)
                except Exception as e:  # noqa: BLE001
                    _log(f"cache sync failed: {e}")
        threading.Thread(target=sync_loop, daemon=True).start()

        from evaluation import eval_extraction
        sys.argv = ["eval_extraction", "--llm", llm, "--sleep", os.environ.get("MUTABIQ_EVAL_SLEEP", "1"),
                    "--workers", os.environ.get("MUTABIQ_EVAL_WORKERS", "4")]
        eval_extraction.main()
        syncing.set()
        _sync_cache(saved)
        _put(f"summary_{llm}", (RESULTS / f"extraction_summary_{llm}.json").read_text(encoding="utf-8"))
        _put(f"fields_{llm}", (RESULTS / f"extraction_fields_{llm}.csv").read_text(encoding="utf-8"))
        _log("finished and stored")
    except Exception as e:  # noqa: BLE001
        _log(f"failed: {type(e).__name__}: {e}")
        _put(f"error_{llm}", f"{type(e).__name__}: {e}")
    finally:
        stop.set()


def start_if_requested():
    llm = os.environ.get("MUTABIQ_RUN_EVAL")
    if llm:
        threading.Thread(target=run, args=(llm,), daemon=True).start()
