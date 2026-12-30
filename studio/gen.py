"""AI-generering via Kie: modellkatalog med priser, kostnadsuppskattning, körning med lokala filer och inlärning av verklig kostnad.

Alla priser i Kie-credits (1 credit = 0,005 USD). Uppskattningar rättas automatiskt: varje körning skriver verklig kostnad till
<HOME>/kostnader.jsonl, och estimate() använder medelvärdet av de senaste körningarna för samma modell/upplösning när det finns.
"""
from __future__ import annotations
import json, time
from datetime import datetime
from pathlib import Path
from .config import HOME
from . import providers as P

USD_PER_CREDIT = 0.005

# Videomodeller: credits per sekund vid 720p. "med_video" = referensvideo skickas med (billigare hos Kie).
VIDEO_MODELS = {
    "bytedance/seedance-2-mini": {"namn": "Seedance 2 Mini", "per_s": {"480p": (2.4, 3.8), "720p": (5.0, 8.2)}, "min_s": 4, "max_s": 15,
                                  "ref_video": True, "rek": True,
                                  "beskrivning": "Snabb och billig. Bra för tester och enkla swappar."},
    "bytedance/seedance-2-fast":  {"namn": "Seedance 2 Fast", "per_s": {"480p": (4.0, 6.8), "720p": (10.0, 15.0)}, "min_s": 4, "max_s": 15,
                                   "ref_video": True,
                                   "beskrivning": "Bättre rörelse och ansikten än Mini."},
    "bytedance/seedance-2":       {"namn": "Seedance 2", "per_s": {"480p": (11.5, 18.0), "720p": (15.0, 24.8)}, "min_s": 4, "max_s": 15,
                                   "ref_video": True,
                                   "beskrivning": "Standardkvalitet."},
    "bytedance/seedance-2-5":     {"namn": "Seedance 2.5", "per_s": {"480p": (17.0, 30.0), "720p": (40.0, 63.0)}, "min_s": 4, "max_s": 15,
                                   "ref_video": True,
                                   "beskrivning": "Bäst när produkten hanteras, öppnas eller jämförs i storlek. Dyrast."},
}
IMAGE_MODELS = {
    "nano-banana-3": {"namn": "Nano Banana 3", "per_bild": {"1K": 4, "2K": 6, "4K": 9, "8K": 18}, "max_refs": 14,
                      "beskrivning": "Bilder: startbilder, karaktärsark, rum, produktark. Upp till 14 referensbilder."},
}


def _learned() -> dict:
    """Medel av verklig kostnad per (modell, nyckel) från de senaste 8 körningarna."""
    p = HOME / "kostnader.jsonl"
    if not p.exists():
        return {}
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    out: dict[str, list[float]] = {}
    for r in rows[-400:]:
        if r.get("per") and r.get("credits"):
            out.setdefault(f"{r['model']}|{r.get('nyckel', '')}", []).append(r["credits"] / r["per"])
    return {k: sum(v[-8:]) / len(v[-8:]) for k, v in out.items()}


def learn(model: str, nyckel: str, credits: float, per: float, vad: str = "", kod: str = "") -> None:
    p = HOME / "kostnader.jsonl"
    with p.open("a") as f:
        f.write(json.dumps({"tid": datetime.now().isoformat(timespec="seconds"), "model": model, "nyckel": nyckel, "credits": credits,
                            "per": per, "vad": vad, "kod": kod}, ensure_ascii=False) + "\n")


def estimate_video(model: str, seconds: float, resolution: str = "720p", with_video: bool = True, ref_seconds: float | None = None) -> dict:
    """Kie tar betalt per sekund för referensvideon + resultatet när en referensvideo skickas med (ref_seconds, standard = lika lång)."""
    m = VIDEO_MODELS.get(model) or next(iter(VIDEO_MODELS.values()))
    seconds = max(m["min_s"], min(m["max_s"], round(seconds)))
    base = m["per_s"].get(resolution, m["per_s"]["720p"])[0 if with_video else 1]
    key = f"{model}|{resolution}:{'v2' if with_video else 'nv'}"
    ref = (seconds if ref_seconds is None else ref_seconds) if with_video else 0
    learned = _learned().get(key)
    per_s = learned if learned else base
    cr = per_s * (seconds + ref)
    return {"model": model, "sekunder": seconds, "ref_sekunder": round(ref, 2), "upplosning": resolution, "credits": round(cr, 1), "usd": round(cr * USD_PER_CREDIT, 3),
            "per_s": round(per_s, 1), "kalla": "verklig (senaste körningar)" if learned else "prislista"}


def estimate_image(model: str = "nano-banana-3", resolution: str = "2K", n: int = 1) -> dict:
    m = IMAGE_MODELS.get(model) or IMAGE_MODELS["nano-banana-3"]
    learned = _learned().get(f"{model}|{resolution}")
    per = learned if learned else m["per_bild"].get(resolution, 6)
    return {"model": model, "antal": n, "upplosning": resolution, "credits": round(per * n, 1), "usd": round(per * n * USD_PER_CREDIT, 3)}


def catalog() -> dict:
    return {"video": [{"id": k, **{x: y for x, y in v.items() if x != "per_s"}, "pris_720p": estimate_video(k, 4, "720p", True)} for k, v in VIDEO_MODELS.items()],
            "bild": [{"id": k, **v, "pris_2k": estimate_image(k, "2K")} for k, v in IMAGE_MODELS.items()],
            "usd_per_credit": USD_PER_CREDIT}


def kie():
    return P.get("video_gen", "kie")


def run_image(prompt: str, refs: list[str | Path], out: Path, aspect: str = "9:16", resolution: str = "2K", model: str = "nano-banana-3",
              log=print, kod: str = "", vad: str = "") -> dict:
    """Generera EN bild med referensbilder (lokala filer eller URL:er). Skriver out och out.with_suffix('.task.json')."""
    k = kie()
    urls = [k.upload(p) if not str(p).startswith("http") else str(p) for p in refs][: IMAGE_MODELS.get(model, {}).get("max_refs", 14)]
    inp = {"prompt": prompt, "aspect_ratio": aspect, "resolution": resolution}
    if urls:
        inp["image_input"] = urls
    res = k.run(model, inp, log=log)
    if not res["urls"]:
        raise RuntimeError("Kie gav ingen bild")
    k.download(res["urls"][0], out)
    out.with_suffix(".task.json").write_text(json.dumps({"model": model, "input": inp, "taskId": res.get("taskId"), "credits": res["credits"],
                                                         "urls": res["urls"]}, indent=1, ensure_ascii=False))
    learn(model, resolution, res["credits"], 1, vad or "bild", kod)
    log(f"  bild klar: {out.name} ({res['credits']:g} credits)")
    return {"fil": str(out), "credits": res["credits"], "taskId": res.get("taskId")}


def run_video(prompt: str, out: Path, model: str = "bytedance/seedance-2-mini", seconds: int = 4, resolution: str = "720p", aspect: str = "9:16",
              first_frame: str | Path | None = None, ref_images: list[str | Path] = (), ref_videos: list[str | Path] = (), audio: bool = False,
              log=print, kod: str = "", vad: str = "") -> dict:
    """Generera ett videoklipp med Seedance. Startbild + referensbilder (produkt, karaktär) + referensvideo (rörelsen från originalet)."""
    m = VIDEO_MODELS.get(model) or VIDEO_MODELS["bytedance/seedance-2-mini"]
    k = kie()
    up = lambda p: k.upload(p) if not str(p).startswith("http") else str(p)  # noqa: E731
    seconds = int(max(m["min_s"], min(m["max_s"], seconds)))
    inp = {"prompt": prompt, "resolution": resolution, "aspect_ratio": aspect, "duration": seconds, "generate_audio": bool(audio)}
    imgs = [up(p) for p in ref_images][:9]
    vids = [up(p) for p in ref_videos][:3]
    if first_frame and not (imgs or vids):
        inp["first_frame_url"] = up(first_frame)
    elif first_frame:   # Kie: startbild och referenser får aldrig skickas ihop, så startbilden blir referensbild 1
        imgs = [up(first_frame), *imgs][:9]
        inp["prompt"] = ("Image 1 is the exact first frame of the output video: start on it and keep its people, product, place, framing and light. "
                         + ("Video 1 is ONLY the motion and camera reference: copy its movement and timing, never the look of its product or people; whatever differs from image 1 must look like image 1. " if vids else "")
                         + ("The other images show the same product/person as in image 1 in detail. " if len(imgs) > 1 else "") + "\n\n" + prompt)
    if imgs:
        inp["reference_image_urls"] = imgs
    if vids:
        inp["reference_video_urls"] = vids
    ref_s = 0.0
    if vids:
        from .video.probe import duration
        ref_s = sum(duration(p) for p in list(ref_videos)[:3] if not str(p).startswith("http"))
    est = estimate_video(model, seconds, resolution, bool(vids), ref_s)
    log(f"  video {m['namn']} {resolution} {seconds} s, uppskattat {est['credits']} credits")
    res = k.run(model, inp, log=log)
    if not res["urls"]:
        raise RuntimeError("Kie gav ingen video")
    k.download(res["urls"][0], out)
    out.with_suffix(".task.json").write_text(json.dumps({"model": model, "input": inp, "taskId": res.get("taskId"), "credits": res["credits"],
                                                         "urls": res["urls"], "uppskattat": est}, indent=1, ensure_ascii=False))
    learn(model, f"{resolution}:{'v2' if vids else 'nv'}", res["credits"], seconds + ref_s, vad or "video", kod)
    log(f"  video klar: {out.name} ({res['credits']:g} credits, uppskattat {est['credits']})")
    return {"fil": str(out), "credits": res["credits"], "uppskattat": est["credits"], "taskId": res.get("taskId")}
