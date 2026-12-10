"""Brands (butiker/produkttester) och deras kort: Characters, Rooms, Personas, Catalog.
Ett brand = en produktprofil produkter/<TAGG>-<brand>.md. Korten sparas som JSON i research/<TAGG>/<typ>.json,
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


def list_brands() -> list[dict]:
    """Alla brands med antal batcher och öppna anteckningar. Taggar som har batcher men ingen profil tas med också."""
    out: dict[str, dict] = {}
    for p in list_products():
        brand = p["fil"].split("-", 1)[1] if "-" in p["fil"] else ""
        out[p["tagg"]] = {"tagg": p["tagg"], "brand": brand, "namn": brand or p["titel"], "titel": p["titel"], "fil": p["fil"],
                          "batcher": {"video": 0, "static": 0}, "oppna": 0, "profil": True}
    for lab in ("video", "static"):
        for b in W.list_batches(lab, max_antal=1000):
            t = b["tagg"]
            out.setdefault(t, {"tagg": t, "brand": "", "namn": t, "titel": t, "fil": "", "batcher": {"video": 0, "static": 0}, "oppna": 0, "profil": False})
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
