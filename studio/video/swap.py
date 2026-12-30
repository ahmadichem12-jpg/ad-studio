"""Create / Swap video: ta ett riktigt klipp och byt personen, miljön eller produkten. Allt annat står kvar.

Flöde (samma som G Studios Create-sida, byggt om här):
  1. klipp     källan (uppladdad fil, länk eller ett klipp i Library) klipps till 4–15 s, max 720p, första bildrutan sparas.   gratis
  2. tolka     Gemini ser klippet och beskriver person, miljö, produkt, kamera och handling. Textmodellen skriver planen
               (Person / Miljö / Produkt / Står kvar) och de två engelska prompterna.                                          ~0,5 credit
  3. startbild Nano Banana 3 gör om första bildrutan med karaktärens, rummets och produktens referensbilder.                   ~6 credits
  4. video     Seedance gör klippet från startbilden, med originalklippet som rörelsereferens och produktfotona som referens. ~5 cr/s (Mini)
  5. qa        Gemini jämför resultatet med originalet och planen: poäng 1–10 och fel (händer, produkt, logga, text).           ~0,5 credit
Resultatet hamnar i Review (att granska). Godkänt kopieras till raw/swap_<id>.mp4 och kan användas i edit.json.

Allt ligger i edits/<KOD>/swaps/<id>/: swap.json (sanningen), clip.mp4, frame.jpg, startbild.png, result.mp4, qa.json.
CLI: python -m studio.video.swap <KOD> <id> tolka | kor | all
"""
from __future__ import annotations
import json, re, shutil, subprocess, sys, uuid
from datetime import datetime
from pathlib import Path
from ..config import HOME, load_settings
from ..workspace import batch_dir, write_laget, tag_of, list_batches
from .. import providers as P, brands as BR, knowledge as K, gen
from .probe import probe, frame_at, contact_sheet, run as sh

ASPECTS = {"9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1.0, "4:3": 4 / 3, "3:4": 3 / 4}


def _dir(kod: str, sid: str, create: bool = False) -> Path:
    if not re.fullmatch(r"[a-z0-9]{4,12}", sid):
        raise ValueError("ogiltigt swap-id")
    d = batch_dir(kod, "video") / "swaps" / sid
    if create:
        d.mkdir(parents=True, exist_ok=True)
    elif not d.exists():
        raise FileNotFoundError(f"swap {sid} finns inte i {kod}")
    return d


def load(kod: str, sid: str) -> dict:
    return json.loads((_dir(kod, sid) / "swap.json").read_text())


def save(s: dict) -> dict:
    s["andrad"] = datetime.now().isoformat(timespec="seconds")
    (_dir(s["kod"], s["id"], True) / "swap.json").write_text(json.dumps(s, indent=1, ensure_ascii=False))
    return s


def nearest_aspect(w: int, h: int) -> str:
    r = (w / h) if h else 9 / 16
    return min(ASPECTS, key=lambda k: abs(ASPECTS[k] - r))


def list_swaps(tagg: str = "", kod: str = "") -> list[dict]:
    out = []
    for b in list_batches("video", max_antal=1000):
        if (tagg and b["tagg"] != tagg) or (kod and b["kod"] != kod):
            continue
        d = batch_dir(b["kod"], "video") / "swaps"
        if not d.exists():
            continue
        for sj in d.glob("*/swap.json"):
            try:
                s = json.loads(sj.read_text())
            except json.JSONDecodeError:
                continue
            out.append({k: s.get(k) for k in ("id", "kod", "tagg", "status", "skapad", "andrad", "onskan", "modell", "sekunder", "kostnad", "namn", "qa", "flera")}
                       | {"har_resultat": (sj.parent / "result.mp4").exists(), "har_startbild": (sj.parent / "startbild.png").exists(),
                          "lank": b["lank"] + f"/swap/{s['id']}"})
    out.sort(key=lambda x: x.get("andrad") or "", reverse=True)
    return out


# ---------------------------------------------------------------- 1. klipp
def hamta_kalla(kalla: str, src: Path) -> str:
    """Hämta källan (länk, Library-klipp eller lokal fil) till src. Returnerar typen."""
    if kalla.startswith("http"):
        from .watch import fetch
        p = fetch(kalla, src.parent / "_dl")
        shutil.move(str(p), src)
        shutil.rmtree(src.parent / "_dl", ignore_errors=True)
        return "lank"
    if kalla.startswith("library:"):
        k2, _, rel = kalla[8:].partition("/")
        shutil.copy2(batch_dir(k2, "video") / rel, src)
        return "library"
    shutil.copy2(kalla, src)
    return "fil"


def new_swap(kod: str, kalla: str, onskan: str, start: float = 0, slut: float | None = None, val: dict | None = None,
             modell: str = "bytedance/seedance-2-mini", sekunder: int = 4, upplosning: str = "720p", namn: str = "") -> dict:
    """kalla = lokal sökväg (uppladdad fil), http-länk (TikTok/Instagram/YouTube/direkt) eller 'library:<KOD>/Exports/<fil>'."""
    sid = uuid.uuid4().hex[:8]
    d = _dir(kod, sid, True)
    src = d / "source.mp4"
    typ = hamta_kalla(kalla, src)
    info = probe(src)
    m = gen.VIDEO_MODELS.get(modell, gen.VIDEO_MODELS["bytedance/seedance-2-mini"])
    sekunder = int(max(m["min_s"], min(m["max_s"], sekunder)))
    if slut is None or slut <= start:
        slut = min(info["langd"], start + sekunder)
    langd = max(2.0, min(15.0, slut - start))
    # klipp till max 720p (Seedance tar 480p/720p som referensvideo), jämna mått, utan ljud om inget finns
    scale = "scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)'"
    sh(["ffmpeg", "-hide_banner", "-y", "-ss", f"{start:.2f}", "-i", str(src), "-t", f"{langd:.2f}", "-vf", scale + ",pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(d / "clip.mp4")])
    frame_at(d / "clip.mp4", 0.05, d / "frame.jpg", width=1080)
    ci = probe(d / "clip.mp4")
    aspect = nearest_aspect(ci["bredd"], ci["hojd"])
    s = {"id": sid, "kod": kod, "tagg": tag_of(kod), "namn": namn or onskan[:60], "skapad": datetime.now().isoformat(timespec="seconds"), "status": "ny",
         "kalla": {"typ": typ, "lank": kalla if typ != "fil" else Path(kalla).name, "start": start, "slut": round(start + langd, 2), "bredd": ci["bredd"], "hojd": ci["hojd"], "langd": round(ci["langd"], 2)},
         "onskan": onskan, "val": {"karaktar": "", "rum": "", "produkter": [], **(val or {})}, "modell": modell, "upplosning": upplosning, "sekunder": sekunder,
         "aspect": aspect, "plan": {}, "analys": {}, "steg": {}, "qa": None, "kostnad": {"uppskattad": estimate(modell, sekunder, upplosning, ci["langd"])["credits"], "verklig": 0.0}}
    save(s)
    write_laget(kod, "video")
    return s


def estimate(modell: str, sekunder: int, upplosning: str = "720p", ref_s: float | None = None) -> dict:
    v = gen.estimate_video(modell, sekunder, upplosning, with_video=True, ref_seconds=ref_s)
    i = gen.estimate_image("nano-banana-3", "2K")
    tot = v["credits"] + i["credits"] + 1.0  # + Gemini tolka och QA
    return {"video": v, "startbild": i, "gemini": 1.0, "credits": round(tot, 1), "usd": round(tot * gen.USD_PER_CREDIT, 2)}


def estimate_for(s: dict) -> dict:
    """Priset för just den här swappen (referensklippets längd räknas med)."""
    return estimate(s["modell"], int(s["sekunder"]), s["upplosning"], s["kalla"].get("langd"))


# ---------------------------------------------------------------- hjälp
def _json_from(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("inget JSON i svaret: " + text[:200])
    return json.loads(m.group(0))


def _card(tagg: str, kind: str, cid: str) -> dict | None:
    return next((c for c in BR.read_cards(tagg, kind) if c["id"] == cid), None) if cid else None


def _card_images(tagg: str, kind: str, card: dict | None, n: int = 4) -> list[Path]:
    if not card:
        return []
    d = BR.image_dir(tagg, kind)
    return [d / f for f in card.get("bilder", []) if (d / f).exists()][:n]


def _product_images(tagg: str, ids: list[str]) -> tuple[list[Path], str]:
    cards = BR.read_cards(tagg, "catalog")
    sel = [c for c in cards if c["id"] in ids] or cards
    imgs, texts = [], []
    for c in sel[:2]:
        imgs += _card_images(tagg, "catalog", c, 3)
        texts.append(f"{c['namn']}: {c['beskrivning']} " + " ".join(f"{k}: {v}." for k, v in c.get("falt", {}).items()))
    return imgs[:4], "\n".join(texts)


def _watch_json(video: Path, prompt: str, log) -> dict:
    system = "Du är en noggrann videoanalytiker. Hitta aldrig på. Svara ENBART med JSON."
    try:
        prov = P.get("video_watch")
        txt = prov.watch_video(str(video), prompt, system)
        log(f"  {prov.name} {prov.model} såg klippet")
        return _json_from(txt)
    except Exception as e:  # noqa: BLE001
        log(f"  (videomodell: {str(e)[:120]}; använder kontaktark)")
        sheet = video.with_suffix(".frames.jpg")
        contact_sheet(video, sheet, fps=2, cols=6, width=220)
        prov = P.get("vision")
        return _json_from(prov.text("Kontaktarket visar 2 bildrutor per sekund av klippet, radvis.\n\n" + prompt, system=system, images=[str(sheet)]))


# ---------------------------------------------------------------- 2. tolka
TOLKA = """Beskriv det här korta klippet så att en bildmodell kan återskapa scenen med en annan person, miljö eller produkt.
Svara med JSON med exakt dessa fält (på engelska, konkret, inga gissningar om varumärke):
{"shot": "kameratyp och bildutsnitt (t.ex. handheld selfie medium shot)", "camera_motion": "kamerarörelse", "action": "vad som händer sekund för sekund",
 "person": {"present": true/false, "description": "ålder, kön, hår, kläder, uttryck, pose", "speaking": true/false},
 "environment": "plats, ljus, tid på dygnet, bakgrundsdetaljer", "product": {"present": true/false, "description": "hur produkten ser ut, var den är, hur den hålls", "brand_visible": "logga/text som syns"},
 "on_screen_text": "text i bild ordagrant", "speech": "tal ordagrant (och språk)", "sound": "musik/ljud", "duration_s": sekunder}"""

PLAN_SYS = """Du planerar en format-swap för en videoannons: ett riktigt klipp där person, miljö och/eller produkt byts ut men rörelsen, kameran och handlingen står kvar.
Regler: produkten får ALDRIG designas om, den kommer från de riktiga produktfotona och beskrivs exakt (form, färg, detaljer, ingen påhittad logga/text).
Personer ska se vardagliga ut (telefonfilmat, ingen modell, synliga porer, naturligt ljus), aldrig som reklam. Ingen text i bild genereras. Svara ENBART med JSON."""

PLAN = """ANALYS AV ORIGINALKLIPPET (från videomodellen):
{analys}

ÖNSKAN FRÅN PERSONEN: {onskan}

VALDA REFERENSER:
- Karaktär: {karaktar}
- Rum/miljö: {rum}
- Produkt (från riktiga foton): {produkt}

PRODUKTPROFIL (utdrag): {profil}

AI-REGLER (utdrag): {ai}

Skriv JSON:
{{"person": {{"byts": true/false, "till": "vem (svenska, en rad)"}}, "miljo": {{"byts": true/false, "till": "vart (svenska, en rad)"}},
 "produkt": {{"byts": true/false, "till": "vad (svenska, en rad)"}}, "star_kvar": "rörelsen, kameran, handlingen … (svenska, en rad)",
 "prompt_startbild": "ENGELSKA. Instruktion till bildmodellen som får första bildrutan som bild 1 och referensbilderna därefter: vad som ska bytas och vad som ska vara exakt lika (utsnitt, pose, ljus, kamera). Beskriv personen/miljön/produkten exakt. Avsluta med: Phone camera realism, natural skin texture, no text, no logos, keep the exact framing and composition of image 1.",
 "prompt_video": "ENGELSKA. Instruktion till videomodellen som får startbilden som första bildruta och originalklippet som rörelsereferens: beskriv rörelsen och handlingen sekund för sekund som i originalet, kameran, och att personen/produkten ska behålla exakt samma utseende som i startbilden i varje bildruta (händer med fem fingrar, produkten byter aldrig form, ingen text, ingen logga)."}}"""


def tolka(kod: str, sid: str, log=print) -> dict:
    s = load(kod, sid)
    d = _dir(kod, sid)
    log(f"== tolka {kod}/{sid}")
    s["analys"] = _watch_json(d / "clip.mp4", TOLKA, log)
    tagg = s["tagg"]
    kar = _card(tagg, "characters", s["val"].get("karaktar", ""))
    rum = _card(tagg, "rooms", s["val"].get("rum", ""))
    _, ptext = _product_images(tagg, s["val"].get("produkter", []))
    profil = K.read_product(tagg)
    profil = profil if not profil.startswith("(") else "(ingen produktprofil än)"
    ai = K.rules("ai")
    prompt = PLAN.format(analys=json.dumps(s["analys"], ensure_ascii=False), onskan=s["onskan"] or "(ingen önskan skriven: byt bara det som behövs för att göra klippet till vårt)",
                         karaktar=(f"{kar['namn']}: {kar['beskrivning']} " + " ".join(f"{k}: {v}." for k, v in kar.get('falt', {}).items())) if kar else "ingen vald (behåll personen eller skapa en vardaglig person som passar brandet)",
                         rum=(f"{rum['namn']}: {rum['beskrivning']}") if rum else "inget valt (behåll miljön)",
                         produkt=ptext or "inga produktkort än: beskriv produkten enligt produktprofilen, aldrig påhittad logga",
                         profil=profil[:3000], ai=ai[:2500] if not ai.startswith("(") else "")
    txt = P.get("text").text(prompt, system=PLAN_SYS, max_tokens=3000)
    s["plan"] = _json_from(txt)
    s["status"] = "tolkad"
    s["steg"]["tolka"] = {"klar": datetime.now().isoformat(timespec="seconds")}
    save(s)
    log("  plan: " + json.dumps({k: v for k, v in s["plan"].items() if not k.startswith("prompt")}, ensure_ascii=False))
    return s


# ---------------------------------------------------------------- 3–5. kör
QA = """Jämför det genererade klippet med planen nedan och leta efter AI-fel. Svara med JSON:
{{"poang": 1-10, "ser_verkligt_ut": 1-10, "produkt_ratt": true/false, "person_ratt": true/false, "fel": ["konkret fel med tidpunkt", ...], "kommentar": "en rad på svenska"}}
PLAN: person {person}; miljö {miljo}; produkt {produkt}; står kvar: {star_kvar}.
Kolla särskilt: händer och fingrar, produktens form/färg/detaljer mellan bildrutor, påhittad text eller logga, ansikte som byter utseende, fysik (saker som flyter), onaturlig rörelse."""


def kor(kod: str, sid: str, log=print) -> dict:
    s = load(kod, sid)
    d = _dir(kod, sid)
    if not s.get("plan"):
        s = tolka(kod, sid, log)
    tagg = s["tagg"]
    kar = _card(tagg, "characters", s["val"].get("karaktar", ""))
    rum = _card(tagg, "rooms", s["val"].get("rum", ""))
    pimgs, _ = _product_images(tagg, s["val"].get("produkter", []))
    kimgs = _card_images(tagg, "characters", kar, 2)
    rimgs = _card_images(tagg, "rooms", rum, 1)
    s["status"] = "kors"
    save(s)
    try:
        # 3. startbild
        log(f"== startbild {kod}/{sid}")
        refs = [d / "frame.jpg", *kimgs, *rimgs, *pimgs]
        notes = []
        if kimgs:
            notes.append(f"Images {2}-{1 + len(kimgs)} show the person to put in the scene; keep her/his exact face, hair and build.")
        if rimgs:
            notes.append(f"Image {2 + len(kimgs)} shows the room/environment to use.")
        if pimgs:
            a = 2 + len(kimgs) + len(rimgs)
            notes.append(f"Images {a}-{a + len(pimgs) - 1} are the REAL product photos: reproduce the product exactly (shape, colour, details), never redesign it, no invented logo or text.")
        prompt = s["plan"]["prompt_startbild"] + "\n\nImage 1 is the original first frame: keep its exact framing, pose, camera angle and lighting. " + " ".join(notes)
        r1 = gen.run_image(prompt, refs, d / "startbild.png", aspect=s["aspect"], resolution="2K", log=log, kod=kod, vad=f"swap {sid} startbild")
        s["steg"]["startbild"] = r1
        s["kostnad"]["verklig"] += r1["credits"]
        save(s)
        # 4. video
        log(f"== video {kod}/{sid}")
        vrefs = [*pimgs[:2], *kimgs[:1]]
        r2 = gen.run_video(s["plan"]["prompt_video"], d / "result.mp4", model=s["modell"], seconds=s["sekunder"], resolution=s["upplosning"], aspect=s["aspect"],
                           first_frame=d / "startbild.png", ref_images=vrefs, ref_videos=[d / "clip.mp4"], audio=False, log=log, kod=kod, vad=f"swap {sid} video")
        s["steg"]["video"] = r2
        s["kostnad"]["verklig"] += r2["credits"]
        save(s)
        # 5. QA
        log(f"== qa {kod}/{sid}")
        try:
            pl = s["plan"]
            q = _watch_json(d / "result.mp4", QA.format(person=pl.get("person", {}).get("till", "-"), miljo=pl.get("miljo", {}).get("till", "-"),
                                                         produkt=pl.get("produkt", {}).get("till", "-"), star_kvar=pl.get("star_kvar", "-")), log)
            (d / "qa.json").write_text(json.dumps(q, indent=1, ensure_ascii=False))
            s["qa"] = q
            log(f"  QA {q.get('poang')}/10: {q.get('kommentar', '')}")
        except Exception as e:  # noqa: BLE001
            s["qa"] = {"fel": [f"QA misslyckades: {str(e)[:200]}"]}
        # resultatet in i batchens råmaterial så att edit.json kan använda det
        raw = batch_dir(kod, "video") / "raw"
        raw.mkdir(exist_ok=True)
        shutil.copy2(d / "result.mp4", raw / f"swap_{sid}.mp4")
        s["status"] = "att_granska"
        s["resultat"] = f"raw/swap_{sid}.mp4"
    except Exception as e:  # noqa: BLE001
        s["status"] = "fel"
        s["fel"] = str(e)[:500]
        log(f"FEL: {e}")
        save(s)
        raise
    save(s)
    write_laget(kod, "video")
    log(f"KLAR swap {sid}: {s['kostnad']['verklig']:g} credits (uppskattat {s['kostnad']['uppskattad']})")
    return s


def set_status(kod: str, sid: str, status: str, av: str = "") -> dict:
    if status not in ("att_granska", "godkand", "avbojd", "ny"):
        raise ValueError("okänd status")
    s = load(kod, sid)
    s["status"] = status
    s["granskad_av"] = av
    return save(s)


def update(kod: str, sid: str, **fields) -> dict:
    s = load(kod, sid)
    for k in ("onskan", "val", "modell", "sekunder", "upplosning", "namn"):
        if k in fields and fields[k] is not None:
            s[k] = fields[k]
    if s.get("flera"):  # en del i en hel video: längden styrs av scenen
        s["sekunder"] = s["flera"]["sekunder"]
    if "plan" in fields and isinstance(fields["plan"], dict):
        s["plan"] = {**s.get("plan", {}), **fields["plan"]}
    s["kostnad"]["uppskattad"] = estimate_for(s)["credits"]
    return save(s)


def delete(kod: str, sid: str) -> dict:
    d = _dir(kod, sid)
    shutil.rmtree(d)
    return {"ok": True}


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__)
        sys.exit(1)
    kod, sid, what = a[0], a[1], a[2]
    if what == "tolka":
        tolka(kod, sid)
    elif what in ("kor", "all"):
        kor(kod, sid)
    else:
        print(__doc__)
