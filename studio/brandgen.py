"""Generering för brandets kort: Characters (karaktärsark + röstförslag), Rooms (bildruta, egna foton, genererade rum),
Catalog (importera produkt från länk, produktark). Allt sparas som kort i research/<TAGG>/<typ>.json + bilder i research/<TAGG>/<typ>/.

Kostar credits (Kie: Nano Banana 3, 2K = 6 credits ≈ 0,03 USD per bild; ElevenLabs röstdesign ≈ gratis/några hundra tecken).
CLI (körs som jobb från appen):  python -m studio.brandgen <TAGG> karaktar <kort-id> | rost <kort-id> | rum <kort-id> | produktark <kort-id> | importera <kort-id> <url>
"""
from __future__ import annotations
import json, re, sys, uuid
from datetime import datetime
from pathlib import Path
import httpx
from .config import HOME
from . import brands as BR, knowledge as K, providers as P, gen
from .video.probe import frame_at
from .workspace import batch_dir

CHAR_SYS = ("Du skriver karaktärsbeskrivningar för en bildmodell. Vardaglig människa som skulle kunna filma sig själv med telefonen: "
            "synliga porer, naturlig asymmetri, inga modelldrag, inga loggor. Svara ENBART med JSON.")
CHAR_PROMPT = """Skapa en återkommande karaktär för brandets annonser.
Önskemål från personen: {wish}
Produktprofil (utdrag): {profil}

Svara med JSON:
{{"namn": "förnamn efternamn (passar marknaden)", "alder": tal, "persona": "svenska, 2 meningar: vem hen är och hur hen pratar",
 "person": "ENGELSKA, ca 90 ord: exakt utseende för bildmodellen (ålder, längd, kroppsbyggnad, ansiktsform, hud med porer och små fel, ögon, ögonbryn, hår, glasögon/smycken)",
 "outfit": "ENGELSKA, en rad: vardagskläder utan loggor", "rost": "ENGELSKA, 2 meningar för röstdesign: ålder, språk och dialekt, tonläge, tempo, känsla", "provtext": "på marknadens språk, 150–250 tecken, låter som karaktären pratar"}}"""


def _save_card(tagg: str, kind: str, card: dict) -> dict:
    cards = BR.read_cards(tagg, kind)
    for i, c in enumerate(cards):
        if c["id"] == card["id"]:
            cards[i] = card
            break
    else:
        cards.append(card)
    BR.write_cards(tagg, kind, cards)
    return card


def _get_card(tagg: str, kind: str, cid: str) -> dict:
    c = next((c for c in BR.read_cards(tagg, kind) if c["id"] == cid), None)
    if not c:
        raise FileNotFoundError(f"kort {cid} finns inte")
    return c


def new_card(tagg: str, kind: str, namn: str = "", beskrivning: str = "", falt: dict | None = None, status: str = "utkast") -> dict:
    c = {"id": f"{kind[:3]}{uuid.uuid4().hex[:6]}", "namn": namn, "beskrivning": beskrivning, "bilder": [], "falt": {"status": status, **(falt or {})}}
    return _save_card(tagg, kind, c)


def _set(tagg: str, kind: str, cid: str, **kw) -> dict:
    c = _get_card(tagg, kind, cid)
    falt = kw.pop("falt", None)
    c.update({k: v for k, v in kw.items() if v is not None})
    if falt:
        c["falt"] = {**c.get("falt", {}), **{k: str(v)[:400] for k, v in falt.items()}}
    return _save_card(tagg, kind, c)


# ---------------------------------------------------------------- Characters
def character(tagg: str, cid: str, log=print) -> dict:
    """Karaktärsark (3 paneler: ansikte nära, helkropp fram, helkropp bak) + ansiktsbild, från beskrivningen i kortet."""
    c = _get_card(tagg, "characters", cid)
    d = BR.image_dir(tagg, "characters")
    refs = [d / f for f in c.get("bilder", []) if (d / f).exists() and not f.startswith(cid)]
    profil = K.read_product(tagg)
    log(f"== karaktär {tagg}/{cid}: skriver beskrivning")
    txt = P.get("text").text(CHAR_PROMPT.format(wish=c.get("beskrivning") or c.get("namn") or "en vardaglig person som passar brandet", profil=profil[:2500]),
                             system=CHAR_SYS, max_tokens=1500)
    j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
    person, outfit = j.get("person", ""), j.get("outfit", "")
    sheet = (f"Character reference sheet on a plain white studio background, three panels side by side in one image: "
             f"left a close-up of the face looking at the camera, middle a full-body front view standing relaxed, right a full-body back view. "
             f"Same person in all three panels. {person} Wearing {outfit}. Photorealistic phone-camera realism, soft even light, visible skin texture, "
             f"no makeup retouching, no text, no labels, no logos, no watermark." + (" Match the face in the reference photos." if refs else ""))
    r1 = gen.run_image(sheet, refs, d / f"{cid}_ark.png", aspect="16:9", resolution="2K", log=log, kod="", vad=f"karaktärsark {cid}")
    face = (f"Close-up portrait photo taken with a phone, head and shoulders, looking at the camera with a small natural smile, soft daylight from a window. "
            f"{person} Wearing {outfit}. Visible pores and fine lines, no retouching, no text, no logos. Exactly the same person as in the reference sheet.")
    r2 = gen.run_image(face, [d / f"{cid}_ark.png"], d / f"{cid}_ansikte.png", aspect="3:4", resolution="1K", log=log, vad=f"ansikte {cid}")
    c["namn"] = c.get("namn") or j.get("namn", "")
    if not c.get("namn") or c["namn"] == c.get("beskrivning"):
        c["namn"] = j.get("namn", c["namn"])
    c["beskrivning"] = j.get("persona", c.get("beskrivning", ""))
    c["bilder"] = [f"{cid}_ark.png", f"{cid}_ansikte.png", *[f for f in c.get("bilder", []) if not f.startswith(cid)]]
    c["falt"] = {**c.get("falt", {}), "status": "utkast", "ålder": str(j.get("alder", "")), "person_en": person[:400], "kläder": outfit[:400],
                 "röstbeskrivning": j.get("rost", "")[:400], "provtext": j.get("provtext", "")[:400], "credits": f"{r1['credits'] + r2['credits']:g}"}
    _save_card(tagg, "characters", c)
    log(f"KLAR karaktär {c['namn']} ({r1['credits'] + r2['credits']:g} credits). Granska i Characters: godkänn eller gör om.")
    return c


def voices(tagg: str, cid: str, extra: str = "", log=print) -> dict:
    """Tre röstförslag (A/B/C) från ElevenLabs röstdesign. Sparas som mp3 i characters/voices/."""
    c = _get_card(tagg, "characters", cid)
    desc = (c["falt"].get("röstbeskrivning") or c["falt"].get("röst") or f"A natural, everyday voice that fits: {c.get('beskrivning', '')}")
    if extra:
        desc = f"{desc} {extra}"
    text = c["falt"].get("provtext", "")
    el = P.get("tts", "elevenlabs")
    log(f"== röstförslag för {c['namn']}")
    previews = el.voice_design(desc, text)
    vd = BR.image_dir(tagg, "characters") / "voices"
    vd.mkdir(exist_ok=True)
    out = []
    for i, p in enumerate(previews[:3]):
        name = f"{cid}_{'ABC'[i]}.mp3"
        (vd / name).write_bytes(p["mp3"])
        out.append({"bokstav": "ABC"[i], "fil": f"voices/{name}", "generated_voice_id": p["generated_voice_id"], "sekunder": p.get("sekunder")})
    (vd / f"{cid}.json").write_text(json.dumps({"beskrivning": desc, "text": text, "forslag": out, "tid": datetime.now().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False))
    _set(tagg, "characters", cid, falt={"röstbeskrivning": desc[:400]})
    log(f"KLAR {len(out)} röstförslag")
    return {"forslag": out}


def voice_pick(tagg: str, cid: str, generated_voice_id: str) -> dict:
    """Spara valt förslag som riktig röst på ElevenLabs-kontot och koppla den till karaktären (roster.json + kortet)."""
    c = _get_card(tagg, "characters", cid)
    el = P.get("tts", "elevenlabs")
    vid = el.voice_create(generated_voice_id, f"{tagg} {c['namn']}", c["falt"].get("röstbeskrivning", c["namn"]))
    p = HOME / "roster.json"
    roster = json.loads(p.read_text()) if p.exists() else {}
    key = re.sub(r"[^a-z0-9]+", "", c["namn"].lower()) or cid
    roster[key] = {"voice": vid, "provider": "elevenlabs", "model": "eleven_v3", "lang": "", "tagg": tagg, "kort": cid}
    p.write_text(json.dumps(roster, indent=1, ensure_ascii=False))
    _set(tagg, "characters", cid, falt={"röst_id": vid, "röst": key})
    return {"voice_id": vid, "roster": key}


# ---------------------------------------------------------------- Rooms
def room_from_frame(tagg: str, kod: str, fil: str, sekund: float, namn: str = "") -> dict:
    """En bildruta ur en video i en batch blir ett rum (gratis)."""
    src = (batch_dir(kod, "video") / fil).resolve()
    if batch_dir(kod, "video").resolve() not in src.parents or not src.exists():
        raise FileNotFoundError(fil)
    c = new_card(tagg, "rooms", namn or f"Ur {kod} vid {sekund:g}s", "", {"källa": f"{kod}/{fil} @ {sekund:g}s"}, status="godkänd")
    out = BR.image_dir(tagg, "rooms") / f"{c['id']}.jpg"
    frame_at(src, sekund, out, width=1080)
    c["bilder"] = [out.name]
    return _save_card(tagg, "rooms", c)


def room(tagg: str, cid: str, log=print) -> dict:
    """Generera ett rum från kortets beskrivning (Nano Banana 3, 2K)."""
    c = _get_card(tagg, "rooms", cid)
    d = BR.image_dir(tagg, "rooms")
    prompt = (f"Phone photo of a real, lived-in location for a user-generated video: {c.get('beskrivning') or c.get('namn')}. "
              + " ".join(f"{k}: {v}." for k, v in c.get("falt", {}).items() if k not in ("status", "credits"))
              + " Natural light, slightly imperfect framing, everyday details, nobody in frame, no text, no logos, realistic phone camera look.")
    r = gen.run_image(prompt, [], d / f"{cid}.png", aspect="9:16", resolution="2K", log=log, vad=f"rum {cid}")
    c["bilder"] = [f"{cid}.png", *[f for f in c.get("bilder", []) if f != f"{cid}.png"]]
    c["falt"] = {**c.get("falt", {}), "status": "utkast", "credits": f"{r['credits']:g}"}
    _save_card(tagg, "rooms", c)
    log(f"KLAR rum {c['namn']} ({r['credits']:g} credits)")
    return c


# ---------------------------------------------------------------- Catalog
def _shopify_json(url: str) -> dict | None:
    m = re.match(r"(https?://[^/]+)(/[^?#]*?/products/([^/?#]+))", url)
    if not m:
        return None
    try:
        r = httpx.get(f"{m.group(1)}{m.group(2)}.json", timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200 and "product" in r.json():
            return r.json()["product"]
    except Exception:  # noqa: BLE001
        return None
    return None


def import_product(tagg: str, cid: str, url: str, log=print) -> dict:
    """Hämta produktbilder och fakta från en produktsida (Shopify-json om det finns, annars og:-taggar och JSON-LD). Gratis.
    Skriver produktprofilen med textmodellen om ingen finns."""
    c = _get_card(tagg, "catalog", cid)
    d = BR.image_dir(tagg, "catalog")
    log(f"== importerar {url}")
    imgs, title, body, price, cmp_price, currency = [], "", "", "", "", ""
    sp = _shopify_json(url)
    if sp:
        title = sp.get("title", "")
        body = re.sub(r"<[^>]+>", " ", sp.get("body_html") or "")
        imgs = [i["src"] for i in sp.get("images", [])][:8]
        v = (sp.get("variants") or [{}])[0]
        price, cmp_price = str(v.get("price", "")), str(v.get("compare_at_price") or "")
    else:
        html = httpx.get(url, timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}).text
        title = (re.search(r'property="og:title" content="([^"]+)"', html) or re.search(r"<title>([^<]+)", html) or [None, ""])[1]
        body = (re.search(r'(?:property="og:description"|name="description") content="([^"]+)"', html) or [None, ""])[1]
        imgs = re.findall(r'property="og:image" content="([^"]+)"', html)[:8]
        for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                j = json.loads(ld)
                items = j if isinstance(j, list) else [j]
                for it in items:
                    if it.get("@type") == "Product":
                        title = it.get("name", title)
                        body = it.get("description", body)
                        im = it.get("image")
                        imgs = (im if isinstance(im, list) else [im]) + imgs if im else imgs
                        off = it.get("offers") or {}
                        off = off[0] if isinstance(off, list) else off
                        price, currency = str(off.get("price", price)), off.get("priceCurrency", "")
            except Exception:  # noqa: BLE001
                pass
    saved = []
    for i, u in enumerate(dict.fromkeys(imgs)):
        try:
            r = httpx.get(u if u.startswith("http") else "https:" + u, timeout=60, follow_redirects=True)
            ext = ".png" if "png" in r.headers.get("content-type", "") else ".jpg"
            name = f"{cid}_{i + 1}{ext}"
            (d / name).write_bytes(r.content)
            saved.append(name)
        except Exception as e:  # noqa: BLE001
            log(f"  (bild {u[:60]}: {str(e)[:80]})")
    body = re.sub(r"\s+", " ", body).strip()
    c["namn"] = c.get("namn") or title[:120]
    c["beskrivning"] = body[:1500]
    c["bilder"] = saved + [f for f in c.get("bilder", []) if f not in saved]
    c["falt"] = {**c.get("falt", {}), "status": "godkänd", "länk": url, "pris": (f"{price} {currency}".strip() if price else c["falt"].get("pris", "")),
                 "före_pris": cmp_price or c["falt"].get("före_pris", "")}
    _save_card(tagg, "catalog", c)
    log(f"  {len(saved)} bilder, '{title[:50]}'")
    if K.read_product(tagg).startswith("("):
        try:
            mall = (HOME / "produkter" / "_mall.md").read_text() if (HOME / "produkter" / "_mall.md").exists() else ""
            txt = P.get("text").text(f"Fyll i produktprofilen från produktsidan. Skriv på svenska, kort och konkret, bara det som står på sidan (hitta inte på priser eller påståenden). "
                                     f"Lämna (FRÅGA) där något saknas.\n\nMALL:\n{mall[:4000]}\n\nSIDA: {title}\nPris: {price} {currency} (före: {cmp_price})\nLänk: {url}\nText: {body[:6000]}",
                                     system="Du skriver produktprofiler för annonsproduktion.", max_tokens=3000)
            brand = re.sub(r"[^a-z0-9]+", "", (re.search(r"https?://(?:www\.)?([^./]+)", url) or [None, "brand"])[1].lower()) or "brand"
            (HOME / "produkter" / f"{tagg}-{brand}.md").write_text(txt)
            log(f"  produktprofil skriven: produkter/{tagg}-{brand}.md")
        except Exception as e:  # noqa: BLE001
            log(f"  (profil ej skriven: {str(e)[:120]})")
    log("KLAR import")
    return c


def product_sheet(tagg: str, cid: str, log=print) -> dict:
    """Produktark: produkten runt om (fram, sida, bak, uppifrån, i handen) från de riktiga fotona. Nano Banana 3, 2K."""
    c = _get_card(tagg, "catalog", cid)
    d = BR.image_dir(tagg, "catalog")
    refs = [d / f for f in c.get("bilder", []) if (d / f).exists() and "_ark" not in f][:8]
    if not refs:
        raise ValueError("inga produktbilder på kortet, importera eller ladda upp först")
    prompt = (f"Product reference sheet on a plain white background, five views of the exact same product in one image: front, side, back, top, and held in a hand for scale. "
              f"The product: {c.get('namn')}. {c.get('beskrivning', '')[:500]} Reproduce the product exactly as in the reference photos: same shape, proportions, colours, materials, "
              f"cords, labels and details. Do not redesign it, do not add any logo or text that is not in the photos. Photorealistic, even soft light, no text, no captions.")
    r = gen.run_image(prompt, refs, d / f"{cid}_ark.png", aspect="16:9", resolution="2K", log=log, vad=f"produktark {cid}")
    c["bilder"] = [f for f in c.get("bilder", []) if f != f"{cid}_ark.png"] + [f"{cid}_ark.png"]
    c["falt"] = {**c.get("falt", {}), "produktark": "utkast", "credits_ark": f"{r['credits']:g}"}
    _save_card(tagg, "catalog", c)
    log(f"KLAR produktark ({r['credits']:g} credits)")
    return c


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__)
        sys.exit(1)
    tagg, what, cid = a[0], a[1], a[2]
    try:
        if what == "karaktar":
            character(tagg, cid)
        elif what == "rost":
            voices(tagg, cid, " ".join(a[3:]))
        elif what == "rum":
            room(tagg, cid)
        elif what == "produktark":
            product_sheet(tagg, cid)
        elif what == "importera":
            import_product(tagg, cid, a[3])
        else:
            print(__doc__)
    except Exception as e:  # noqa: BLE001
        kind = {"karaktar": "characters", "rost": "characters", "rum": "rooms", "produktark": "catalog", "importera": "catalog"}.get(what)
        if kind:
            try:
                _set(tagg, kind, cid, falt={"status": "fel", "fel": str(e)[:300]})
            except Exception:  # noqa: BLE001
                pass
        print(f"FEL: {e}")
        sys.exit(1)
