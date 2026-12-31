"""Brand (butik, t.ex. Norwik) -> produkter (P007, P009) -> batcher, och produkternas kort: Characters, Rooms, Personas, Catalog.
En produkt hör till ett brand genom filnamnet produkter/<TAGG>-<brand>.md. Brandets visningsnamn, och brands utan produkter, ligger i brands.json. Korten sparas som JSON i research/<TAGG>/<typ>.json,
bilder i research/<TAGG>/<typ>/. Allt ligger i arbetsytan, inget utanför."""
from __future__ import annotations
import json, re
from pathlib import Path
from .config import HOME
from . import workspace as W
from .knowledge import list_products

KINDS = ("characters", "rooms", "personas", "catalog")


def _research(tagg: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", tagg):
        raise ValueError("ogiltig tagg")
    d = HOME / "research" / tagg
    d.mkdir(parents=True, exist_ok=True)
    return d


def _produktnamn(titel: str, tagg: str, brand: str) -> str:
    """'norwik · P007 · Nödsovesäck' -> 'Nödsovesäck'."""
    delar = [d.strip() for d in titel.split("·")]
    return " · ".join(d for d in delar if d and d.lower() != tagg.lower() and shop_id(d) != shop_id(brand) and not d.startswith("<"))


def _shops_fil() -> dict[str, str]:
    p = HOME / "brands.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def shop_id(namn: str) -> str:
    return re.sub(r"[^a-z0-9åäöæø]+", "-", (namn or "").lower()).strip("-")


def list_shops() -> list[dict]:
    """Alla brands med sina produkttaggar. Produkter utan brand hamnar inte här."""
    sparade = _shops_fil()
    out = {i: {"id": i, "namn": n, "produkter": []} for i, n in sparade.items()}
    for p in list_brands():
        if p["brand"]:
            i = p["brand"].lower()
            out.setdefault(i, {"id": i, "namn": p["brand"][:1].upper() + p["brand"][1:], "produkter": []})["produkter"].append(p["tagg"])
    return sorted(out.values(), key=lambda x: x["namn"].lower())


def create_shop(namn: str) -> dict:
    namn = " ".join((namn or "").split())[:60]
    i = shop_id(namn)
    if not i:
        raise ValueError("skriv ett namn på brandet, t.ex. Norwik")
    if any(s["id"] == i for s in list_shops()):
        raise ValueError(f"brandet {namn} finns redan")
    (HOME / "brands.json").write_text(json.dumps({**_shops_fil(), i: namn}, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"id": i, "namn": namn, "produkter": []}


def add_product(shop: str, tagg: str, produkt: str = "") -> dict:
    """Lägger en produkt under ett brand. Har taggen redan batcher följer de med, inget flyttas."""
    s = next((x for x in list_shops() if x["id"] == shop), None)
    if not s:
        raise ValueError(f"brandet {shop} finns inte")
    tagg, produkt = (tagg or "").strip().upper(), " ".join((produkt or "").split())[:120]
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_]*", tagg):
        raise ValueError("produktkoden får bara ha bokstäver och siffror, t.ex. P009")
    d = HOME / "produkter"
    for p in list_products():
        if p["tagg"].upper() == tagg and "-" in p["fil"]:
            raise ValueError(f"{tagg} finns redan under {p['fil'].split('-', 1)[1]}")
    ny = d / f"{tagg}-{shop}.md"
    if (d / f"{tagg}.md").exists():
        (d / f"{tagg}.md").rename(ny)
    else:
        mall = d / "_mall.md"
        txt = mall.read_text(encoding="utf-8") if mall.exists() else "# <Brand> · <TAGG> · <Produkt>\n"
        ny.write_text(txt.replace("<Brand>", s["namn"], 1).replace("<TAGG>", tagg).replace("<Produkt>", produkt, 1), encoding="utf-8")
    return {"tagg": tagg, "brand": shop, "fil": ny.stem}


def list_brands() -> list[dict]:
    """Alla brands med antal batcher och öppna anteckningar. Taggar som har batcher men ingen profil tas med också."""
    out: dict[str, dict] = {}
    for p in list_products():
        brand = p["fil"].split("-", 1)[1] if "-" in p["fil"] else ""
        out[p["tagg"]] = {"tagg": p["tagg"], "brand": brand, "namn": brand or p["titel"], "titel": p["titel"], "fil": p["fil"], "produkt": _produktnamn(p["titel"], p["tagg"], brand),
                          "batcher": {"video": 0, "static": 0}, "oppna": 0, "profil": True}
    for lab in ("video", "static"):
        for b in W.list_batches(lab, max_antal=1000):
            t = b["tagg"]
            out.setdefault(t, {"tagg": t, "brand": "", "namn": t, "titel": t, "fil": "", "produkt": "", "batcher": {"video": 0, "static": 0}, "oppna": 0, "profil": False})
            out[t]["batcher"][lab] += 1
            out[t]["oppna"] += b["oppna_anteckningar"]
    return sorted(out.values(), key=lambda x: x["tagg"])


def read_cards(tagg: str, kind: str) -> list[dict]:
    if kind not in KINDS:
        raise ValueError("okänd korttyp")
    p = _research(tagg) / f"{kind}.json"
    return json.loads(p.read_text()) if p.exists() else []


def write_cards(tagg: str, kind: str, cards: list[dict]) -> list[dict]:
    if kind not in KINDS:
        raise ValueError("okänd korttyp")
    clean = []
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            continue
        clean.append({"id": str(c.get("id") or f"{kind[:3]}{i+1}"), "namn": str(c.get("namn", ""))[:120], "beskrivning": str(c.get("beskrivning", ""))[:4000],
                      "bilder": [str(x) for x in c.get("bilder", []) if isinstance(x, str) and "/" not in x and ".." not in x][:12],
                      "falt": {str(k)[:40]: str(v)[:400] for k, v in (c.get("falt") or {}).items()}})
    (_research(tagg) / f"{kind}.json").write_text(json.dumps(clean, indent=2, ensure_ascii=False))
    return clean


def image_dir(tagg: str, kind: str) -> Path:
    if kind not in KINDS:
        raise ValueError("okänd korttyp")
    d = _research(tagg) / kind
    d.mkdir(exist_ok=True)
    return d


def swaps(tagg: str = "") -> list[dict]:
    """'Library': alla färdiga klipp (alla versioner av alla varianter) för brandet, nyast först."""
    out = []
    for b in W.list_batches("video", max_antal=1000):
        if tagg and b["tagg"] != tagg:
            continue
        ex = W.exports(b["kod"], "video")
        appr = {a["fil"] for a in W.approvals(b["kod"], "video").values()}
        for v, vs in ex.items():
            for x in vs:
                out.append({"kod": b["kod"], "tagg": b["tagg"], "variant": v, "version": x["version"], "fil": x["fil"], "kb": x["storlek_kb"],
                            "godkand": x["fil"] in appr, "andrad": x.get("andrad", b["andrad"]), "lank": b["lank"]})
    out.sort(key=lambda x: x["andrad"], reverse=True)
    return out
