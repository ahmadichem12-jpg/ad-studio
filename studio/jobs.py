"""Bakgrundsjobb (rendering, QA, generering) som körs som underprocesser med logg.

jobs/<id>.json = status, jobs/<id>.log = utskrift. Ett tungt jobb (ffmpeg, whisper) i taget per batch.
"""
from __future__ import annotations
import json, os, subprocess, sys, threading, time, uuid
from datetime import datetime
from pathlib import Path
from .config import HOME, ROOT_DIR

JOBS_DIR = HOME / "jobs"
_lock = threading.Lock()
_procs: dict[str, subprocess.Popen] = {}


def _path(jid: str) -> Path:
    return JOBS_DIR / f"{jid}.json"


def _save(j: dict) -> None:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    _path(j["id"]).write_text(json.dumps(j, indent=2, ensure_ascii=False))


def get(jid: str) -> dict | None:
    p = _path(jid)
    return json.loads(p.read_text()) if p.exists() else None


def log_tail(jid: str, rader: int = 40) -> str:
    p = JOBS_DIR / f"{jid}.log"
    if not p.exists():
        return ""
    lines = p.read_text(errors="replace").splitlines()
    return "\n".join(lines[-rader:])


def job_log(jid: str) -> str:
    return log_tail(jid, 100000)


def list_jobs(max_antal: int = 20, kod: str = "") -> list[dict]:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    js = []
    for p in JOBS_DIR.glob("*.json"):
        try:
            j = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        if kod and j.get("kod") != kod:
            continue
        js.append(j)
    js.sort(key=lambda j: j.get("start", ""), reverse=True)
    return js[:max_antal]


def running() -> list[dict]:
    return [j for j in list_jobs(200) if j["status"] in ("startar", "körs")]


def running_for(kod: str) -> dict | None:
    for j in running():
        if j.get("kod") == kod:
            return j
    return None


def start(namn: str, argv: list[str], kod: str = "", lab: str = "", kostnad: str = "gratis", cwd: Path | None = None,
          env: dict | None = None, steg: str = "") -> dict:
    """Starta `argv` som underprocess. Returnerar jobbet (följ det med get/log_tail)."""
    jid = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
    j = {"id": jid, "namn": namn, "steg": steg, "kod": kod, "lab": lab, "kostnad": kostnad, "status": "startar",
         "start": datetime.now().isoformat(timespec="seconds"), "slut": None, "returkod": None, "argv": argv}
    _save(j)
    logf = open(JOBS_DIR / f"{jid}.log", "w")
    e = dict(os.environ, STUDIO_HOME=str(HOME), PYTHONUNBUFFERED="1", PYTHONPATH=str(ROOT_DIR))
    if env:
        e.update(env)
    proc = subprocess.Popen(argv, stdout=logf, stderr=subprocess.STDOUT, cwd=str(cwd or ROOT_DIR), env=e)
    with _lock:
        _procs[jid] = proc
    j["status"] = "körs"
    j["pid"] = proc.pid
    _save(j)

    def waiter():
        rc = proc.wait()
        logf.close()
        jj = get(jid) or j
        jj["status"] = "klar" if rc == 0 else ("stoppad" if rc < 0 else "fel")
        jj["returkod"] = rc
        jj["slut"] = datetime.now().isoformat(timespec="seconds")
        _save(jj)
        with _lock:
            _procs.pop(jid, None)
        if jj.get("kod") and jj.get("lab"):
            try:
                from .workspace import write_laget
                write_laget(jj["kod"], jj["lab"])
            except Exception:
                pass
    threading.Thread(target=waiter, daemon=True).start()
    return j


def start_module(namn: str, module: str, args: list[str], **kw) -> dict:
    return start(namn, [sys.executable, "-m", module, *args], **kw)


def stop(jid: str) -> dict:
    with _lock:
        p = _procs.get(jid)
    j = get(jid)
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        return {"ok": True, "id": jid}
    if j and j["status"] in ("startar", "körs") and j.get("pid"):
        try:
            os.kill(j["pid"], 15)
        except ProcessLookupError:
            pass
        j["status"] = "stoppad"
        _save(j)
        return {"ok": True, "id": jid}
    return {"ok": False, "id": jid, "fel": "jobbet körs inte"}


def wait(jid: str, timeout: float = 3600) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = get(jid)
        if j and j["status"] not in ("startar", "körs"):
            return j
        time.sleep(1)
    return get(jid) or {}
