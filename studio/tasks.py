"""'Kör uppgift': en Claude på servern gör en hel uppgift i bakgrunden (som i en Claude Code-chatt) med studions filer och skills.
Körs med Claude Code-CLI (`claude -p`) om den finns, annars med Anthropic API i en enkel verktygsloop (bash/läs/skriv i arbetsytan).
tasks/<id>.json = status, tasks/<id>.log = allt Claude gjort, tasks/<id>.out = svaret."""
from __future__ import annotations
import json, os, shutil, subprocess, sys, threading, uuid
from datetime import datetime
from pathlib import Path
from .config import HOME, load_settings, get_key
from .knowledge import read_skill, rules

TASKS = HOME / "tasks"


def _save(t):
    TASKS.mkdir(exist_ok=True)
    (TASKS / f"{t['id']}.json").write_text(json.dumps(t, indent=2, ensure_ascii=False))


def get(tid: str) -> dict | None:
    p = TASKS / f"{tid}.json"
    if not p.exists():
        return None
    t = json.loads(p.read_text())
    log = TASKS / f"{tid}.log"
    out = TASKS / f"{tid}.out"
    t["logg"] = log.read_text(errors="replace")[-6000:] if log.exists() else ""
    t["svar"] = out.read_text(errors="replace") if out.exists() else ""
    return t


def recent(n=10) -> list[dict]:
    TASKS.mkdir(exist_ok=True)
    ts = sorted(TASKS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:n]
    return [{k: v for k, v in json.loads(p.read_text()).items() if k != "prompt"} for p in ts]


def system_prompt(skill: str, kod: str, lab: str, godkann_kostnad: bool) -> str:
    s = load_settings()
    parts = [f"Du är editorn i {s['studio_namn']}, en annonsverkstad. Arbetsytan är {HOME} (regler/, skills/, produkter/, research/, edits/, statics/).",
             "Prata svenska. Läs LÄGET.md i batchen först. Produktionssteg körs med: python3 -m studio.video.build <KOD> plan|A|all, "
             "python3 -m studio.video.qa <KOD> <export>, python3 -m studio.video.watch <KOD> <export> --mode review, "
             "python3 -m studio.video.voices <KOD> say <röst> \"text\" <namn>, python3 -m studio.video.prep <KOD> probe|sheets|zoom|transcribe|hamta, "
             "python3 -m studio.statics.generate <KOD> [--cost] [V1 ...], python3 -m studio.statics.compose <KOD> V1 photos/<fil>, python3 -m studio.statics.qa <KOD>, "
             "python3 -m studio.cli notes <lab> <KOD> list|reply <id> \"svar\"|done <id>.",
             "Exports skrivs aldrig över: varje bygge blir en ny version. Publicera aldrig själv. Ladda aldrig upp något utanför arbetsytan.",
             ("Allt som kostar credits (röster, musik, bilder, Gemini-granskning) är GODKÄNT av personen för den här uppgiften." if godkann_kostnad else
              "INGET som kostar credits (röster, musik, bildgenerering, videogranskning med Gemini) får köras i den här uppgiften: räkna ut kostnaden, skriv den i svaret och stanna där."),
             "HUSREGLER:\n" + rules("annonsregler")[:12000]]
    if skill:
        parts.append(f"SKILL {skill}:\n" + read_skill(skill)[:20000])
    if kod:
        parts.append(f"Batchen gäller: {kod} ({lab}).")
    return "\n\n".join(parts)


def run(uppgift: str, skill: str = "", kod: str = "", lab: str = "video", modell: str = "opus", godkann_kostnad: bool = False,
        fortsatt: str = "") -> dict:
    tid = fortsatt or f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
    prev = get(tid) if fortsatt else None
    t = {"id": tid, "uppgift": uppgift, "skill": skill, "kod": kod, "lab": lab, "modell": modell, "godkann_kostnad": godkann_kostnad,
         "status": "startar", "start": datetime.now().isoformat(timespec="seconds"), "slut": None, "verktyg": [],
         "session": prev.get("session") if prev else None, "lank": ""}
    if kod:
        from .workspace import link
        t["lank"] = link(kod, lab)
    _save(t)
    threading.Thread(target=_run, args=(t,), daemon=True).start()
    return {k: v for k, v in t.items()}


def _run(t: dict):
    log = open(TASKS / f"{t['id']}.log", "a")
    out_p = TASKS / f"{t['id']}.out"
    sysmsg = system_prompt(t["skill"], t["kod"], t["lab"], t["godkann_kostnad"])
    env = dict(os.environ, STUDIO_HOME=str(HOME), PYTHONPATH=str(Path(__file__).resolve().parent.parent))
    t["status"] = "körs"; _save(t)
    try:
        if load_settings()["modeller"]["agent"].get("provider", "claude-cli") == "claude-cli" and shutil.which("claude"):
            cmd = ["claude", "-p", t["uppgift"], "--model", t["modell"], "--output-format", "stream-json", "--verbose",
                   "--append-system-prompt", sysmsg, "--permission-mode", "acceptEdits",
                   "--allowedTools", "Bash,Read,Edit,Write,Glob,Grep"]
            if t.get("session"):
                cmd += ["--resume", t["session"]]
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, cwd=str(HOME), env=env, text=True)
            t["pid"] = p.pid; _save(t)
            final = ""
            for line in p.stdout:
                log.write(line); log.flush()
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if ev.get("session_id"):
                    t["session"] = ev["session_id"]
                if ev.get("type") == "assistant":
                    for c in ev.get("message", {}).get("content", []):
                        if c.get("type") == "tool_use":
                            t["verktyg"].append(f"{c['name']}: {json.dumps(c.get('input', {}), ensure_ascii=False)[:120]}")
                            _save(t)
                if ev.get("type") == "result":
                    final = ev.get("result", "")
            p.wait()
            out_p.write_text(final)
            t["status"] = "klar" if p.returncode == 0 else "fel"
        else:
            from .agent_loop import run_agent
            final = run_agent(t["uppgift"], sysmsg, log, t)
            out_p.write_text(final)
            t["status"] = "klar"
    except Exception as e:  # noqa: BLE001
        log.write(f"\nFEL: {e}\n"); t["status"] = "fel"; t["fel"] = str(e)[:500]
    t["slut"] = datetime.now().isoformat(timespec="seconds")
    _save(t); log.close()
    if t.get("kod"):
        try:
            from .workspace import write_laget
            write_laget(t["kod"], t["lab"])
        except Exception:
            pass


def stop(tid: str) -> dict:
    t = get(tid)
    if not t:
        return {"ok": False, "fel": "finns inte"}
    if t.get("pid"):
        try:
            os.kill(t["pid"], 15)
        except ProcessLookupError:
            pass
    t["status"] = "stoppad"; t.pop("logg", None); t.pop("svar", None); _save(t)
    return {"ok": True}
