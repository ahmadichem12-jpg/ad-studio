"""Reservagent utan Claude Code-CLI: Anthropic Messages API med tre verktyg (bash, läs, skriv) inne i arbetsytan."""
from __future__ import annotations
import json, subprocess
from pathlib import Path
import httpx
from .config import HOME, get_key, load_settings

TOOLS = [
    {"name": "bash", "description": "Kör ett shell-kommando i arbetsytan (python3 -m studio.... för produktionssteg).",
     "input_schema": {"type": "object", "properties": {"cmd": {"type": "string"}}, "required": ["cmd"]}},
    {"name": "las", "description": "Läs en textfil (relativ sökväg i arbetsytan).",
     "input_schema": {"type": "object", "properties": {"fil": {"type": "string"}}, "required": ["fil"]}},
    {"name": "skriv", "description": "Skriv (ersätt) en textfil i arbetsytan.",
     "input_schema": {"type": "object", "properties": {"fil": {"type": "string"}, "text": {"type": "string"}}, "required": ["fil", "text"]}},
]


def _safe(fil: str) -> Path:
    p = (HOME / fil).resolve()
    if HOME.resolve() not in p.parents and p != HOME.resolve():
        raise ValueError("utanför arbetsytan")
    return p


def run_agent(task: str, system: str, log, t: dict, max_turns: int = 60) -> str:
    model = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}.get(t.get("modell", "opus"), t.get("modell"))
    msgs = [{"role": "user", "content": task}]
    for _ in range(max_turns):
        r = httpx.post("https://api.anthropic.com/v1/messages", timeout=600,
                       headers={"x-api-key": get_key("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"},
                       json={"model": model, "max_tokens": 8000, "system": system, "tools": TOOLS, "messages": msgs})
        if r.status_code >= 400:
            raise RuntimeError(f"Anthropic {r.status_code}: {r.text[:300]}")
        j = r.json()
        msgs.append({"role": "assistant", "content": j["content"]})
        results = []
        for c in j["content"]:
            if c["type"] == "text":
                log.write(c["text"] + "\n"); log.flush()
            elif c["type"] == "tool_use":
                inp = c["input"]
                t["verktyg"].append(f"{c['name']}: {json.dumps(inp, ensure_ascii=False)[:120]}")
                from .tasks import _save; _save(t)
                try:
                    if c["name"] == "bash":
                        pr = subprocess.run(inp["cmd"], shell=True, cwd=str(HOME), capture_output=True, text=True, timeout=1800)
                        out = (pr.stdout + pr.stderr)[-8000:]
                    elif c["name"] == "las":
                        out = _safe(inp["fil"]).read_text()[:40000]
                    else:
                        p = _safe(inp["fil"]); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(inp["text"]); out = "ok"
                except Exception as e:  # noqa: BLE001
                    out = f"FEL: {e}"
                log.write(f"[{c['name']}] {json.dumps(inp, ensure_ascii=False)[:300]}\n{out[:1500]}\n"); log.flush()
                results.append({"type": "tool_result", "tool_use_id": c["id"], "content": out})
        if j.get("stop_reason") != "tool_use":
            return "".join(c.get("text", "") for c in j["content"] if c["type"] == "text")
        msgs.append({"role": "user", "content": results})
    return "(max antal steg nått)"
