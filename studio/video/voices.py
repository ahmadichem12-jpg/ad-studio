"""Röster (TTS) till raw/vo/<namn>.mp3 med ordtider. Karaktärer i <HOME>/roster.json: {"anna": {"voice": "<id>", "provider": "elevenlabs", "lang": "sv"}}.
python -m studio.video.voices <KOD> say <karaktär|röst-id> "<text>" <filnamn>
python -m studio.video.voices list"""
from __future__ import annotations
import json, sys
from pathlib import Path
from ..config import HOME
from ..workspace import batch_dir, write_laget
from .. import providers as P
from .transcribe import save_words


def roster() -> dict:
    p = HOME / "roster.json"
    return json.loads(p.read_text()) if p.exists() else {}


def say(kod: str, karaktar: str, text: str, filnamn: str, lang: str = "") -> Path:
    d = batch_dir(kod)
    r = roster().get(karaktar, {})
    prov = P.get("tts", r.get("provider", ""), r.get("model", ""))
    voice = r.get("voice", karaktar)
    audio, words = prov.tts(text, voice, lang or r.get("lang", ""))
    out = d / "raw" / "vo" / (filnamn if filnamn.endswith(".mp3") else filnamn + ".mp3")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(audio)
    if words:
        save_words(out, words)
    (out.with_suffix(".txt")).write_text(text)
    print(f"KLAR {out.relative_to(d)} ({len(audio)//1024} kB, ordtider: {'ja' if words else 'nej'})")
    write_laget(kod)
    return out


def list_voices() -> list[dict]:
    out = [{"id": k, "namn": k, "roster": True, **v} for k, v in roster().items()]
    try:
        out += P.get("tts").voices()
    except Exception as e:  # noqa: BLE001
        out.append({"fel": str(e)[:200]})
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "list":
        print(json.dumps(list_voices(), indent=1, ensure_ascii=False))
    elif len(a) >= 5 and a[1] == "say":
        say(a[0], a[2], a[3], a[4], a[5] if len(a) > 5 else "")
    else:
        print(__doc__)
