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

        if llm == "gemini":
            _fill_gemini_cache(saved)
        syncing.set()
        _sync_cache(saved)
        from evaluation import eval_extraction
        sys.argv = ["eval_extraction", "--llm", llm]          # every answer now comes from the cache
        eval_extraction.main()
        summary = json.loads((RESULTS / f"extraction_summary_{llm}.json").read_text(encoding="utf-8"))
        times = _get_times()
        if times:                                              # real call times recorded while filling the cache
            summary["mean_seconds_per_api_call"] = round(sum(times.values()) / len(times), 2)
            summary["timed_calls"] = len(times)
        summary["model"] = os.environ.get("MUTABIQ_GEMINI_MODEL", "")
        _put(f"summary_{llm}", json.dumps(summary, indent=2))
        _put(f"fields_{llm}", (RESULTS / f"extraction_fields_{llm}.csv").read_text(encoding="utf-8"))
        _log("finished and stored")
    except Exception as e:  # noqa: BLE001
        _log(f"failed: {type(e).__name__}: {e}")
        _put(f"error_{llm}", f"{type(e).__name__}: {e}")
    finally:
        stop.set()


def _get_times() -> dict:
    with engine.begin() as c:
        row = c.execute(text("SELECT content FROM eval_store WHERE name = 'times_gemini'")).first()
    return json.loads(row[0]) if row else {}


def _retry_delay(err: str) -> float:
    """Seconds Google asks us to wait (RetryInfo), or 10 minutes when it doesn't say."""
    import re
    m = re.search(r"retryDelay'?\"?:\s*'?\"?(\d+)(?:\.\d+)?s", err) or re.search(r"retry in (\d+(?:\.\d+)?)s", err)
    return float(m.group(1)) + 5 if m else 600.0


def _fill_gemini_cache(saved: set):
    """Calls Gemini once per PDF or image, one at a time, waiting whenever the quota is reached, until all are answered."""
    from app.extraction.extractors import GeminiExtractor
    ex = GeminiExtractor(retries=1)
    gts = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(Path("data/synthetic/ground_truth").glob("*.json"))]
    files = [Path("data/synthetic/documents") / g["file"] for g in gts
             if not g.get("duplicate_of") and not g["file"].endswith(".xlsx")]
    times = _get_times()
    gap = float(os.environ.get("MUTABIQ_EVAL_SLEEP", "1"))
    workers = int(os.environ.get("MUTABIQ_EVAL_WORKERS", "4"))
    lock = threading.Lock()
    state = {"shown": False}

    def one(f):
        while True:
            t0 = time.time()
            try:
                ex.extract(f)
                with lock:
                    times[f.name] = round(time.time() - t0, 2)
                time.sleep(gap)
                return
            except Exception as e:  # noqa: BLE001
                err = str(e)
                with lock:
                    if not state["shown"]:
                        _log(f"first error in full: {err[:1500]}")
                        state["shown"] = True
                wait = _retry_delay(err) if "429" in err or "RESOURCE_EXHAUSTED" in err else 60
                _log(f"{f.name}: {type(e).__name__}; waiting {wait:.0f} s")
                time.sleep(wait)

    from concurrent.futures import ThreadPoolExecutor
    todo = [f for f in files if not ex_cached(ex, f)]
    _log(f"{len(files) - len(todo)} of {len(files)} documents already answered; {workers} at a time")
    with ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(one, todo), 1):
            if i % 10 == 0 or i == len(todo):
                _log(f"{len(files) - len(todo) + i} of {len(files)} answered")
                with lock:
                    _put("times_gemini", json.dumps(times))
                _sync_cache(saved)
    _put("times_gemini", json.dumps(times))


def ex_cached(ex, path: Path) -> bool:
    import hashlib
    key = hashlib.sha256(path.read_bytes()).hexdigest()[:24]
    return (CACHE / ex.name.replace(":", "_") / f"{key}.json").exists()


def start_if_requested():
    llm = os.environ.get("MUTABIQ_RUN_EVAL")
    if llm:
        threading.Thread(target=run, args=(llm,), daemon=True).start()
