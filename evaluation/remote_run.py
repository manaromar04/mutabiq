"""Runs the extraction evaluation on the deployed server (used when the evaluation can't run elsewhere).

Started by the web app when the environment variable MUTABIQ_RUN_EVAL is set to "gemini".

On the free Gemini tier each model has its own small daily request limit, so the runner works down a list of
models (MUTABIQ_EVAL_MODELS). For each model it reads the PDF and image invoices in a balanced order (round robin
across format and language), so that if the daily limit stops it early, the invoices it did read are still an even
sample. It stops at the first model that reads every invoice; otherwise the model that read the most is scored.
Every answer and its timing are copied into the database as they arrive, so a restart continues where it stopped.
Results: SELECT name, content FROM eval_store WHERE name NOT LIKE 'cache/%';
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import text

from app.web.db import engine

CACHE = Path(os.environ.get("MUTABIQ_CACHE", ".cache/extraction"))
RESULTS = Path("evaluation/results")
DATA = Path("data/synthetic")
# the live demo's model (MUTABIQ_GEMINI_MODEL on Render) is skipped, so the demo keeps its own free quota
DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-2.5-flash-lite,gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash,gemini-3.7-flash"


def _log(msg):
    print(f"[remote-eval] {msg}", flush=True)


# ------------------------------------------------------------------ database store
def _setup():
    with engine.begin() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS eval_store (name VARCHAR(300) PRIMARY KEY, content TEXT, "
                       "updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))


def _put(name, content):
    with engine.begin() as c:
        c.execute(text("DELETE FROM eval_store WHERE name = :n"), {"n": name})
        c.execute(text("INSERT INTO eval_store (name, content) VALUES (:n, :c)"), {"n": name, "c": content})


def _get(name):
    with engine.begin() as c:
        row = c.execute(text("SELECT content FROM eval_store WHERE name = :n"), {"n": name}).first()
    return row[0] if row else None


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


# ------------------------------------------------------------------ helpers
def _keep_awake(stop: threading.Event):
    url = os.environ.get("RENDER_EXTERNAL_URL")
    while url and not stop.wait(240):          # free instances sleep after a while without outside requests
        try:
            urllib.request.urlopen(url + "/health", timeout=20).read()
        except Exception as e:  # noqa: BLE001
            _log(f"keep-awake failed: {e}")


def _retry_delay(err: str) -> float:
    m = re.search(r"retryDelay'?\"?:\s*'?\"?(\d+)(?:\.\d+)?s", err) or re.search(r"retry in (\d+(?:\.\d+)?)s", err)
    return float(m.group(1)) + 2 if m else 60.0


def _balanced_files() -> list[Path]:
    """PDF and image invoices in round-robin order across (format, language), so any prefix is an even sample."""
    gts = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "ground_truth").glob("*.json"))]
    by = defaultdict(list)
    for g in gts:
        if not g.get("duplicate_of") and not g["file"].endswith(".xlsx"):
            by[(g["variant"], g["language"])].append(DATA / "documents" / g["file"])
    out, groups = [], [by[k] for k in sorted(by)]
    while any(groups):
        for grp in groups:
            if grp:
                out.append(grp.pop(0))
    return out


class DailyLimit(Exception):
    pass


def _fill(model: str, saved: set) -> int:
    """Reads every invoice with one model until done or the model's daily limit is reached. Returns how many are answered."""
    from app.extraction.extractors import GeminiExtractor, is_cached
    ex = GeminiExtractor(model=model, retries=1)
    files = _balanced_files()
    times = json.loads(_get(f"times_{model}") or "{}")
    lock, stop = threading.Lock(), threading.Event()

    def one(f):
        while not stop.is_set():
            t0 = time.time()
            try:
                ex.extract(f)
                with lock:
                    times[f.name] = round(time.time() - t0, 2)
                return
            except Exception as e:  # noqa: BLE001
                err = str(e)
                if "429" in err or "RESOURCE_EXHAUSTED" in err:
                    wait = _retry_delay(err)
                    if wait > 900 or "PerDay" in err:
                        limit = re.search(r"quotaValue'?\"?:\s*'?\"?(\d+)", err)
                        _log(f"{model}: daily free limit reached (limit {limit.group(1) if limit else '?'})")
                        stop.set()
                        return
                    time.sleep(wait)
                elif "404" in err or "NOT_FOUND" in err or "not supported" in err.lower():
                    _log(f"{model}: not usable ({err[:200]})")
                    stop.set()
                    return
                else:
                    _log(f"{f.name}: {type(e).__name__}: {err[:200]}; retrying in 20 s")
                    time.sleep(20)

    todo = [f for f in files if not is_cached(ex, f)]
    _log(f"{model}: {len(files) - len(todo)} of {len(files)} already answered")
    workers = int(os.environ.get("MUTABIQ_EVAL_WORKERS", "4"))
    with ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(one, todo), 1):
            if i % 10 == 0:
                with lock:
                    _put(f"times_{model}", json.dumps(times))
                _sync_cache(saved)
                _log(f"{model}: {len(times)} timed answers so far")
    _put(f"times_{model}", json.dumps(times))
    _sync_cache(saved)
    answered = sum(1 for f in files if is_cached(ex, f))
    _log(f"{model}: {answered} of {len(files)} answered")
    return answered


# ------------------------------------------------------------------ main
def run(llm: str):
    _setup()
    if _get(f"summary_{llm}") and not os.environ.get("MUTABIQ_RUN_EVAL_FORCE"):
        _log(f"summary_{llm} already stored; nothing to do")
        return
    stop = threading.Event()
    threading.Thread(target=_keep_awake, args=(stop,), daemon=True).start()
    try:
        saved = _restore_cache()
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])   # keep a reference while the list pages load
        visible = {m.name.removeprefix("models/") for m in client.models.list()}
        ladder = [m for m in os.environ.get("MUTABIQ_EVAL_MODELS", DEFAULT_MODELS).split(",")
                  if m in visible and m != os.environ.get("MUTABIQ_GEMINI_MODEL")]
        _log(f"model order: {ladder}")
        total = len(_balanced_files())
        counts = {}
        for model in ladder:
            counts[model] = _fill(model, saved)
            _put("eval_progress", json.dumps(counts))
            if counts[model] == total:
                break
        best = max(counts, key=counts.get)
        _log(f"scoring {best} on {counts[best]} of {total} invoices")
        demo_model = os.environ.get("MUTABIQ_GEMINI_MODEL")
        os.environ["MUTABIQ_GEMINI_MODEL"] = best          # only while scoring; the web app keeps its own model
        from evaluation import eval_extraction
        sys.argv = ["eval_extraction", "--llm", llm, "--cached-only"]
        try:
            eval_extraction.main()
        finally:
            if demo_model:
                os.environ["MUTABIQ_GEMINI_MODEL"] = demo_model
            else:
                os.environ.pop("MUTABIQ_GEMINI_MODEL", None)
        summary = json.loads((RESULTS / f"extraction_summary_{llm}.json").read_text(encoding="utf-8"))
        times = json.loads(_get(f"times_{best}") or "{}")
        if times:
            summary["mean_seconds_per_api_call"] = round(sum(times.values()) / len(times), 2)
            summary["timed_calls"] = len(times)
        summary["model"] = best
        summary["pdf_and_image_documents_available"] = total
        summary["pdf_and_image_documents_scored"] = counts[best]
        summary["models_tried"] = counts
        _put(f"summary_{llm}", json.dumps(summary, indent=2))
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
