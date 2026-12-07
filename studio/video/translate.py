"""Översätt en batch till en annan marknad: ny batch <KOD>-<LAND>, manus och texter översatta av språkmodellen,
nya röster (TTS) för röstfiler, råmaterialet läses från originalbatchen (raw_from), alla varianter byggs.
python -m studio.video.translate <KOD> <språkkod no|da|fi|de|en> [röst-id/karaktär]"""
from __future__ import annotations
import json, sys
from pathlib import Path
from ..workspace import batch_dir, create_batch, write_laget
from .. import providers as P
from .voices import say
from .build import Builder

LANG_NAMES = {"sv": "svenska", "no": "norska (bokmål)", "da": "danska", "fi": "finska", "de": "tyska", "en": "engelska",
              "fr": "franska", "it": "italienska", "nl": "nederländska", "es": "spanska"}


def translate_texts(texts: dict[str, str], src: str, dst: str) -> dict[str, str]:
    """{id: text} -> {id: översatt}. Håller samma antal ord ungefär, naturligt talspråk, siffror som siffror."""
    rules_p = batch_dir.__globals__["HOME"] / "regler" / "oversattning.md"
    extra = rules_p.read_text() if rules_p.exists() else ""
    prompt = (f"Översätt följande annonsrepliker från {LANG_NAMES.get(src, src)} till {LANG_NAMES.get(dst, dst)}. "
              "Naturligt talspråk som en person i målgruppen säger det, inte ordagrant. Behåll produktnamn, siffror som siffror, "
              "samma ton och ungefär samma längd (det ska passa en voiceover). Behåll inledande 'POV:' om det finns.\n"
              + (f"\nRegler:\n{extra}\n" if extra else "") +
              "\nSvara med JSON: samma nycklar, översatta värden.\n\n" + json.dumps(texts, ensure_ascii=False, indent=1))
    out = P.text(prompt, function="oversatt", json_mode=True)
    out = out.strip().strip("`")
    if out.startswith("json"):
        out = out[4:]
    return json.loads(out)


def translate_batch(kod: str, lang: str, voice: str = "", build: bool = True) -> str:
    src_dir = batch_dir(kod)
    edit = json.loads((src_dir / "edit.json").read_text())
    new_kod = f"{kod}-{lang.upper()}"
    create_batch(new_kod)
    dst = batch_dir(new_kod)
    # samla texter
    texts = {}
    for pn, p in edit["delar"].items():
        for i, v in enumerate(p.get("voice", [])):
            if v.get("script"):
                texts[f"{pn}/voice/{i}"] = v["script"]
        for i, t in enumerate(p.get("texts", [])):
            texts[f"{pn}/texts/{i}"] = t["text"]
        for i, pz in enumerate(p.get("pauses", [])):
            texts[f"{pn}/pauses/{i}"] = pz["after"]
    print(f"översätter {len(texts)} texter {edit.get('sprak','sv')} -> {lang}")
    tr = translate_texts(texts, edit.get("sprak", "sv"), lang)
    for key, val in tr.items():
        pn, kind, i = key.split("/")
        edit["delar"][pn][kind][int(i)]["script" if kind == "voice" else ("text" if kind == "texts" else "after")] = val
    edit["sprak"] = lang
    edit["raw_from"] = edit.get("raw_from") or kod
    edit["kod"] = new_kod
    # nya röster för röstfiler (A-roll kan inte översättas: varnas)
    for pn, p in edit["delar"].items():
        for i, v in enumerate(p.get("voice", [])):
            if "file" in v:
                name = Path(v["file"]).stem
                say(new_kod, voice or "default", v["script"], name, lang)
                v["file"] = f"raw/vo/{name}.mp3"
            elif "clip" in v:
                print(f"WARN {pn} voice {i}: A-roll ({v['clip']}) kan inte översättas, ersätt med röstfil eller dubba")
    for pn, p in edit["delar"].items():
        for s in p.get("shots", []):
            if "until" in s and f"{pn}" in tr.__str__():
                pass
    (dst / "edit.json").write_text(json.dumps(edit, indent=2, ensure_ascii=False))
    if (src_dir / "brief.md").exists():
        (dst / "brief.md").write_text(f"Översättning av {kod} till {lang}.\n\n" + (src_dir / "brief.md").read_text())
    write_laget(new_kod)
    print(f"ny batch {new_kod}. OBS: 'until'-ord i shots pekar på originalspråket: kontrollera med plan.")
    if build:
        b = Builder(new_kod)
        for v in b.edit["varianter"]:
            out = b.build(v)
            from .qa import check
            check(new_kod, out.name, write_notes=True)
    return new_kod


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(2)
    translate_batch(a[0], a[1], a[2] if len(a) > 2 else "", "--no-build" not in a)
