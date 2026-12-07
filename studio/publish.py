"""Publicering: knappen 🚀 Publish lägger batchen i kön; kön körs direkt här (lokalt + valfri webhook + valfri Notion-sida).
Filerna kopieras till publicerat/<KOD>/V-1.mp4 ... (godkända versioner), webhooken får JSON med länkar."""
from __future__ import annotations
import json, shutil
from datetime import datetime
from pathlib import Path
import httpx
from .config import HOME, load_settings, get_key
from .workspace import batch_dir, approvals, all_approved, set_publish_state, publish_state, link, tag_of


def queue(kod: str, lab: str = "video", av: str = "") -> dict:
    if not all_approved(kod, lab):
        raise ValueError("alla varianter måste vara godkända innan publicering")
    files = {v: a["fil"] for v, a in approvals(kod, lab).items()}
    st = {"status": "queued", "files": files, "av": av, "tid": datetime.now().isoformat(timespec="minutes")}
    set_publish_state(kod, lab, st)
    try:
        return run(kod, lab)
    except Exception as e:  # noqa: BLE001
        st.update(status="failed", fel=str(e)[:500])
        set_publish_state(kod, lab, st)
        return st


def run(kod: str, lab: str) -> dict:
    st = publish_state(kod, lab)
    d = batch_dir(kod, lab)
    out = HOME / "publicerat" / kod
    out.mkdir(parents=True, exist_ok=True)
    published = []
    for i, (v, fil) in enumerate(sorted(st["files"].items()), 1):
        ext = Path(fil).suffix
        dst = out / (f"V-{i}{ext}" if lab == "video" else f"V{i}{ext}")
        shutil.copy2(d / "Exports" / fil, dst)
        published.append(str(dst.relative_to(HOME)))
    st["publicerade_filer"] = published
    s = load_settings()["publicering"]
    payload = {"kod": kod, "lab": lab, "tagg": tag_of(kod), "filer": published, "lank": link(kod, lab),
               "brief": (d / "brief.md").read_text()[:5000] if (d / "brief.md").exists() else ""}
    if s.get("webhook"):
        r = httpx.post(s["webhook"], json=payload, timeout=60)
        st["webhook"] = r.status_code
    if s.get("notion_database_id") and get_key("NOTION_API_KEY"):
        r = httpx.post("https://api.notion.com/v1/pages", timeout=60,
                       headers={"Authorization": f"Bearer {get_key('NOTION_API_KEY')}", "Notion-Version": "2022-06-28"},
                       json={"parent": {"database_id": s["notion_database_id"]},
                             "properties": {"Name": {"title": [{"text": {"content": kod}}]}},
                             "children": [{"object": "block", "type": "paragraph", "paragraph": {"rich_text": [
                                 {"text": {"content": f"{lab} · {', '.join(published)} · {payload['lank']}"}}]}}]})
        st["notion"] = r.json().get("url") if r.status_code < 400 else f"fel {r.status_code}"
    st["status"] = "done"
    st["klar"] = datetime.now().isoformat(timespec="minutes")
    set_publish_state(kod, lab, st)
    return st
