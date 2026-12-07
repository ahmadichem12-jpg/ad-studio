"""Automatisk QA på en export: längd, tystnad i rösten, ljudnivå, format, brand-ord, safe zone, plan-varningar.
QA-noter läggs i appen (av = "QA"). python -m studio.video.qa <KOD> <export.mp4> [--dry]"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from ..config import load_settings
from ..workspace import batch_dir, add_note, notes, update_note
from .probe import probe, loudness, silences


def check(kod: str, fil: str, write_notes: bool = False) -> list[dict]:
    d = batch_dir(kod)
    out = d / "Exports" / fil
    if not out.exists():
        raise FileNotFoundError(fil)
    st = load_settings()
    edit = json.loads((d / "edit.json").read_text()) if (d / "edit.json").exists() else {}
    plan = json.loads(out.with_suffix(".plan.json").read_text()) if out.with_suffix(".plan.json").exists() else {}
    res: list[dict] = []
    def add(niva, text, sekund=0.0):
        res.append({"niva": niva, "text": text, "sekund": round(float(sekund), 2)})
    info = probe(out)
    fmt = edit.get("format") or st["format"]
    if (info["bredd"], info["hojd"]) != (int(fmt["w"]), int(fmt["h"])):
        add("FAIL", f"fel upplösning {info['bredd']}x{info['hojd']} (ska vara {fmt['w']}x{fmt['h']})")
    if not info["ljud"]:
        add("FAIL", "videon saknar ljudspår")
    if edit.get("max_len") and info["langd"] > float(edit["max_len"]) + 0.3:
        add("FAIL", f"längd {info['langd']:.1f}s över taket {edit['max_len']}s")
    elif info["langd"] < 4:
        add("WARN", f"bara {info['langd']:.1f}s lång")
    for w in plan.get("warns", []):
        add("FAIL" if "tar slut" in w or "hittar inte" in w else "WARN", "plan: " + w)
    # tystnad i rösten
    voice = d / ".work" / plan.get("variant", "") / "voice.wav"
    if voice.exists():
        pauses = {p.get("after", "").lower() for p in plan.get("pauses", [])}
        words = [w for p in plan.get("delar", []) for w in [{**x, "start": x["start"] + p["start"], "end": x["end"] + p["start"]} for x in p.get("words", [])]]
        for s, e in silences(voice, -40, st["qa"]["max_tystnad"]):
            if s < 0.1 or e > info["langd"] - 0.3:
                continue
            before = [w for w in words if w["end"] <= s + 0.15]
            if before and before[-1]["text"].lower().strip(".,!?") in {p.strip(".,!?") for p in pauses}:
                continue
            add("WARN", f"tystnad {e - s:.2f}s i rösten vid {s:.1f}s (avsiktlig? skriv den i pauses)", s)
    lk = loudness(out)
    if lk:
        tgt = float(st["qa"]["mal_lufs"])
        if abs(lk["lufs"] - tgt) > 2:
            add("WARN", f"ljudnivå {lk['lufs']:.1f} LUFS (mål {tgt})")
        if lk["peak"] > -0.5:
            add("WARN", f"toppar {lk['peak']:.1f} dBFS, risk för distorsion")
    # brand-ord i manus
    scripts = " ".join(v.get("script", "") for p in edit.get("delar", {}).values() for v in p.get("voice", []))
    for bw in edit.get("brand_words", []):
        if bw.lower() in scripts.lower() and bw not in scripts:
            add("FAIL", f"brandnamnet '{bw}' är felstavat/fel versaler i manuset")
    # safe zone
    sz = st["safe_zone"]
    cap_y = (edit.get("captions") or {}).get("y", st["captions"]["y"])
    for pn, p in edit.get("delar", {}).items():
        y = p.get("caption_y", cap_y)
        if y < sz["top"] + 0.05 or y > 1 - sz["bottom"] - 0.05:
            add("WARN", f"{pn}: captions på y={y} ligger nära/utanför safe zone (topp {sz['top']}, botten {sz['bottom']})")
        for t in p.get("texts", []):
            if t.get("y", 0.2) < sz["top"]:
                add("WARN", f"{pn}: texten '{t['text'][:20]}' ligger i toppens safe zone")
    if not res:
        add("PASS", "inga automatiska anmärkningar")
    if write_notes:
        # ersätt gamla QA-noter för samma fil
        for n in notes(kod):
            if n["fil"] == fil and n.get("av") == "QA" and n["status"] == "open":
                update_note(kod, n["id"], status="done")
        for r in res:
            if r["niva"] in ("FAIL", "WARN"):
                add_note(kod, fil, f"[{r['niva']}] {r['text']}", sekund=r["sekund"], av="QA")
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    dry = "--dry" in a
    a = [x for x in a if x != "--dry"]
    for r in check(a[0], a[1], write_notes=not dry):
        print(f"{r['niva']:4} {r['sekund']:6.1f}s  {r['text']}")
