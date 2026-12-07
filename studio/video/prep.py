"""Förberedelser (gratis): probe, sheets (kontaktark per klipp), zoom (bilder/s i ett intervall), transcribe, hamta (länkar -> raw/).
python -m studio.video.prep <KOD> probe | sheets | zoom B011 6 12 [4] | transcribe [klipp ...] | hamta B001=<url> ..."""
from __future__ import annotations
import json, re, shutil, subprocess, sys
from pathlib import Path
import httpx
from ..workspace import batch_dir, write_laget
from .probe import probe, contact_sheet, duration, extract_audio
from .transcribe import get_words


def clips(d: Path) -> list[Path]:
    return sorted(p for p in (d / "raw").glob("*") if p.is_file() and p.suffix.lower() in (".mp4", ".mov", ".m4v", ".webm", ".mkv"))


def do_probe(kod: str) -> list[dict]:
    d = batch_dir(kod)
    out = [probe(p) for p in clips(d)]
    out += [probe(p) | {"typ": "röst"} for p in sorted((d / "raw" / "vo").glob("*.mp3"))]
    (d / "raw" / "probe.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for o in out:
        print(f"{o['fil']:24} {o['langd']:6.2f}s {o['bredd']}x{o['hojd']} {o['fps']}fps ljud={'ja' if o['ljud'] else 'nej'}")
    return out


def do_sheets(kod: str) -> list[Path]:
    d = batch_dir(kod)
    out = []
    for p in clips(d):
        o = d / "raw" / f"overview_{p.stem}.jpg"
        contact_sheet(p, o, fps=0.5 if duration(p) > 20 else 1.0, cols=6, width=220)
        out.append(o); print(f"kontaktark raw/{o.name}")
    return out


def do_zoom(kod: str, clip: str, start: float, end: float, fps: float = 4) -> Path:
    d = batch_dir(kod)
    from .build import Builder
    src = next(p for p in clips(d) if p.stem == clip)
    o = d / "raw" / f"zoom_{clip}_{start:g}-{end:g}.jpg"
    contact_sheet(src, o, fps=fps, cols=8, width=200, start=start, end=end)
    print(f"zoom raw/{o.name}")
    return o


def do_transcribe(kod: str, names: list[str]) -> dict:
    d = batch_dir(kod)
    out = {}
    targets = [p for p in clips(d) if not names or p.stem in names] + [p for p in (d / "raw" / "vo").glob("*.mp3") if not names or "vo" in names or p.stem in names]
    for p in targets:
        wav = p if p.suffix == ".mp3" else d / ".work" / f"{p.stem}.wav"
        if p.suffix != ".mp3":
            wav.parent.mkdir(exist_ok=True); extract_audio(p, wav)
        ws, src = get_words(wav, "", "")
        if src == "uniform":
            print(f"{p.name}: ingen STT-leverantör (lägg in ElevenLabs/OpenAI-nyckel eller installera faster-whisper)")
            continue
        text = " ".join(w.text for w in ws)
        (p.with_suffix(p.suffix + ".txt")).write_text(text)
        out[p.name] = text
        print(f"== {p.name} ({src})\n{text}\n")
        for w in ws:
            print(f"  {w.start:6.2f}-{w.end:6.2f} {w.text}")
    return out


def do_fetch(kod: str, items: list[str]) -> list[str]:
    """B001=<url>: direktlänk (mp4/mov), Google Drive-länk (måste vara delad 'alla med länken') eller sidlänk (yt-dlp)."""
    d = batch_dir(kod)
    done = []
    for it in items:
        name, url = it.split("=", 1)
        m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=)([\w-]+)", url)
        if m:
            url = f"https://drive.google.com/uc?export=download&id={m.group(1)}&confirm=t"
        out = d / "raw" / f"{name}.mp4"
        if re.search(r"(youtube|youtu\.be|tiktok|instagram|facebook)\.", url):
            subprocess.run(["yt-dlp", "-f", "bv*[height<=1080]+ba/b", "--merge-output-format", "mp4", "-o", str(out), url], check=True)
        else:
            with httpx.stream("GET", url, follow_redirects=True, timeout=600) as r:
                r.raise_for_status()
                ct = r.headers.get("content-type", "")
                if "text/html" in ct:
                    raise RuntimeError(f"{name}: länken gav en webbsida, inte en fil (är Drive-filen delad 'alla med länken'?)")
                if "quicktime" in ct:
                    out = out.with_suffix(".mov")
                with out.open("wb") as f:
                    for chunk in r.iter_bytes():
                        f.write(chunk)
        print(f"hämtad raw/{out.name} ({out.stat().st_size // 1024} kB)")
        done.append(out.name)
    write_laget(kod)
    return done


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(2)
    kod, cmd, rest = a[0], a[1], a[2:]
    {"probe": lambda: do_probe(kod), "sheets": lambda: do_sheets(kod),
     "zoom": lambda: do_zoom(kod, rest[0], float(rest[1]), float(rest[2]), float(rest[3]) if len(rest) > 3 else 4),
     "transcribe": lambda: do_transcribe(kod, rest), "hamta": lambda: do_fetch(kod, rest)}[cmd]()
