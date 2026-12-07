"""Gemensamma operationer som både REST-API:t och MCP-servern använder (samma namn som verktygen)."""
from __future__ import annotations
import json, sys
from pathlib import Path
from . import workspace as W, jobs, tasks, knowledge as K, publish as PUB
from .config import HOME, load_settings, save_settings, keys_status, set_key, users
from . import providers as P
from .video.edit_schema import DOC as EDIT_DOC
from .statics.job_schema import DOC as JOB_DOC

STEG = {
    "prep":            {"lab": "video", "kostnad": "gratis", "vad": "argument = probe | sheets | zoom KLIPP FRÅN TILL [bilder/s] | transcribe [klipp ...]", "mod": "studio.video.prep"},
    "hamta":           {"lab": "video", "kostnad": "gratis", "vad": "hämta råmaterial till raw/: argument = ['B001=<länk>', ...] (Drive-länk delad 'alla med länken', direktlänk eller YouTube/TikTok)", "mod": "studio.video.prep"},
    "plan":            {"lab": "video", "kostnad": "gratis", "vad": "tidslinje och captions per variant, renderar inget", "mod": "studio.video.build"},
    "bygg":            {"lab": "video", "kostnad": "gratis", "vad": "rendera: argument = [A] | [all] (standard all). Automatisk QA på varje export", "mod": "studio.video.build"},
    "qa":              {"lab": "video", "kostnad": "gratis", "vad": "argument = [exportfil]; QA-noter läggs i appen", "mod": "studio.video.qa"},
    "granska":         {"lab": "video", "kostnad": "videomodell (Gemini) ca 1 anrop per video", "vad": "argument = [exportfil, ...]; FAIL-rader blir anteckningar", "mod": "studio.video.watch"},
    "rost":            {"lab": "video", "kostnad": "TTS, ca 1 credit per tecken", "vad": "argument = [karaktär/röst-id, text, filnamn] -> raw/vo/<filnamn>.mp3 med ordtider", "mod": "studio.video.voices"},
    "musik":           {"lab": "video", "kostnad": "musikmodell, ca 1 låt", "vad": "argument = [prompt, namn, sekunder] -> music/<namn>.mp3", "mod": "studio.video.music"},
    "sfx":             {"lab": "video", "kostnad": "ljudeffekt, liten", "vad": "argument = [prompt, namn, sekunder] -> raw/sfx/<namn>.mp3", "mod": "studio.video.music"},
    "oversatt":        {"lab": "video", "kostnad": "språkmodell + ny röst per replik", "vad": "argument = [språkkod no|da|fi|de|en, röst]. Ny batch <KOD>-<LAND>, alla varianter byggs", "mod": "studio.video.translate"},
    "static_kostnad":  {"lab": "static", "kostnad": "gratis", "vad": "räknar ut kostnaden för static_generera", "mod": "studio.statics.generate"},
    "static_generera": {"lab": "static", "kostnad": "bildmodell per bild, gånger best-of", "vad": "argument = [V1 V2] (tomt = alla)", "mod": "studio.statics.generate"},
    "static_komponera": {"lab": "static", "kostnad": "gratis", "vad": "bara texten ändrad: argument = [V1, photos/V1_v2.png] -> ny version", "mod": "studio.statics.compose"},
    "static_qa":       {"lab": "static", "kostnad": "domare, ca 1 anrop per bild", "vad": "argument = [V1 ...] (tomt = alla)", "mod": "studio.statics.qa"},
}


def whoami(user: str = "owner") -> dict:
    u = users().get(user, {"role": "owner"})
    s = load_settings()
    return {"login": user, "role": u.get("role", "owner"), "brands": u.get("brands"),
            "far": "allt, även publicera, radera och arkivera" if u.get("role") == "owner" else "redigera och godkänna",
            "tjanster": [n for n, c in P.available().items() if c["klar"]], "studio": s["bas_url"], "namn": s["studio_namn"]}


def starta(tagg: str = "") -> dict:
    s = load_settings()
    m = K.map_of_knowledge(tagg)
    m["studio"] = s["studio_namn"]
    m["sa_jobbar_vi"] = ("Tänkandet (koncept, manus, hooks, klippbeslut) gör du själv med kunskapen här. Produktionen gör studion på servern med "
                         "produktion(kod, steg). Ska en video klippas: kör klipp_batch(kod) först och följ flödet. Inget som kostar credits utan att personen sagt ja.")
    return m


def klipp_batch(kod: str) -> dict:
    st = W.batch_state(kod, "video")
    facit = []
    for b in W.list_batches("video", max_antal=200):
        if b["tagg"] == st["tagg"] and b["kod"] != kod and b["godkanda"]:
            facit.append({"kod": b["kod"], "godkanda": b["godkanda"], "lank": b["lank"]})
    return {
        "flode": [
            "1. Läs LÄGET.md, brief.md och edit.json i batchen (nedan). Läs regler/annonsregler.md (och ljud.md, ai.md vid behov).",
            "2. Se och hör allt innan något klipps: produktion(kod,'prep',['probe']), ['sheets'] och läs varje overview_*.jpg (filer under raw/), ['transcribe'] för tal.",
            "3. Härma facit: läs edit.json i godkända batcher för samma tagg (listan 'facit').",
            "4. Skriv edit.json (skriv_batchfil) med _why på varje shot. Följ edit-dokumentationen nedan.",
            "5. produktion(kod,'plan') och åtgärda varje WARN. Sedan produktion(kod,'bygg',['A']) en variant i taget.",
            "6. QA körs automatiskt. Kör produktion(kod,'granska',[export]) (kostar) när personen sagt ja. Åtgärda allt som är sant.",
            "7. Lämna över: länk + kort sammanfattning (vad som följer briefen, vad du valde annorlunda och varför, vad QA hittade).",
        ],
        "facit": facit, "edit_dokumentation": EDIT_DOC, "batch": st,
        "edit_json": W.read_file(kod, "edit.json") if (W.batch_dir(kod) / "edit.json").exists() else "",
        "brief": st["extra"].get("brief.md", ""),
    }


def produktion(kod: str, steg: str, argument: list[str] | None = None, lab: str = "video", godkann_kostnad: bool = False) -> dict:
    if not steg:
        return {k: {"lab": v["lab"], "kostnad": v["kostnad"], "vad": v["vad"]} for k, v in STEG.items()}
    if steg not in STEG:
        raise ValueError(f"okänt steg {steg}; finns: {', '.join(STEG)}")
    cfg = STEG[steg]
    lab = cfg["lab"]
    W.batch_dir(kod, lab)
    if cfg["kostnad"] != "gratis" and not godkann_kostnad:
        extra = {}
        if steg == "static_generera":
            from .statics.generate import cost
            extra = cost(kod, argument or None)
        return {"status": "kräver godkännande", "kostnad": cfg["kostnad"], **extra,
                "hur": "fråga personen; kör sedan samma anrop med godkann_kostnad=True"}
    if jobs.running_for(kod):
        return {"status": "upptagen", "jobb": jobs.running_for(kod), "hur": "vänta tills jobbet är klart (jobbstatus)"}
    a = argument or []
    args = {
        "prep": [kod, *(a or ["probe"])], "hamta": [kod, "hamta", *a], "plan": [kod, "plan"], "bygg": [kod, *(a or ["all"])],
        "qa": [kod, *a], "granska": [kod, *a, "--mode", "review"], "rost": [kod, "say", *a], "musik": [kod, "musik", *a],
        "sfx": [kod, "sfx", *a], "oversatt": [kod, *a], "static_kostnad": [kod, "--cost", *a], "static_generera": [kod, *a],
        "static_komponera": [kod, *a], "static_qa": [kod, *a],
    }[steg]
    j = jobs.start_module(f"{steg} {kod}", cfg["mod"], args, kod=kod, lab=lab, kostnad=cfg["kostnad"], steg=steg,
                          cwd=Path(__file__).resolve().parent.parent)
    return {"status": "startad", "jobb_id": j["id"], "hur": "följ med jobbstatus(kod) eller uppgift_status; bygg tar några minuter"}


def jobbstatus(kod: str = "", lab: str = "video", rader: int = 40) -> dict:
    out = {"kors_nu": jobs.running()}
    if kod:
        js = jobs.list_jobs(10, kod)
        out["batch"] = kod
        out["jobb"] = js
        if js:
            out["logg"] = jobs.log_tail(js[0]["id"], rader)
    return out


def gor_anteckningarna(kod: str, lab: str = "video", godkann_kostnad: bool = False, av: str = "") -> dict:
    opp = [n for n in W.notes(kod, lab) if n["status"] == "open"]
    if not opp:
        return {"status": "inga öppna anteckningar"}
    if lab == "static" and not godkann_kostnad:
        from .statics.generate import cost
        return {"status": "kräver godkännande", "oppna": len(opp), **cost(kod), "hur": "kör igen med godkann_kostnad=True när personen sagt ja"}
    rows = []
    for n in opp:
        where = f"{n['sekund']}s" if n.get("x") is None else f"x={n['x']}, y={n['y']}"
        rows.append(f"- [{n['id']}] {n['fil']} @ {where}: {n['text']}")
    txt = "\n".join(rows)
    uppgift = (f"Gör de öppna anteckningarna i batchen {kod} ({lab}). Läs LÄGET.md först. Anteckningar:\n{txt}\n\n"
               "Ändra edit.json/job.json, bygg bara de varianter som berörs (ny version), kontrollera med QA, och svara på varje anteckning "
               f"med `python3 -m studio.cli notes {lab} {kod} reply <id> \"vad som ändrades, i vN\"` och markera den klar med `done <id>`. "
               "Är en anteckning tvetydig: svara med en fråga och låt den vara öppen. Avsluta med en kort rapport.")
    return tasks.run(uppgift, skill="ad-editing" if lab == "video" else "static-lab", kod=kod, lab=lab, godkann_kostnad=godkann_kostnad)


def credits() -> dict:
    return {"leverantorer": P.credits(), "kors_nu": len(jobs.running())}


def settings_public() -> dict:
    s = load_settings()
    return {**s, "nycklar": keys_status(), "leverantorer": P.available(), "home": str(HOME)}
