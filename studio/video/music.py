"""Musikbädd och ljudeffekter. python -m studio.video.music <KOD> musik "<prompt>" <namn> <sekunder> | sfx "<prompt>" <namn> <sekunder>"""
from __future__ import annotations
import sys
from pathlib import Path
from ..workspace import batch_dir, write_laget
from .. import providers as P


def music(kod: str, prompt: str, namn: str, seconds: float) -> Path:
    d = batch_dir(kod)
    out = d / "music" / f"{namn}.mp3"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(P.get("musik").music(prompt + ", no vocals, instrumental", seconds))
    print(f"KLAR music/{out.name}")
    write_laget(kod)
    return out


def sfx(kod: str, prompt: str, namn: str, seconds: float) -> Path:
    d = batch_dir(kod)
    out = d / "raw" / "sfx" / f"{namn}.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(P.get("sfx").sfx(prompt, seconds))
    print(f"KLAR raw/sfx/{out.name}")
    return out


def beats(path: str | Path) -> list[float]:
    """Slagen i en låt (för att lägga klipp på takten). Enkel onset-detektering med ffmpeg + numpy-fri energi."""
    import subprocess, array
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True)
    a = array.array("h"); a.frombytes(r.stdout)
    hop = 160  # 20 ms
    env = [sum(abs(x) for x in a[i:i + hop]) / hop for i in range(0, len(a) - hop, hop)]
    out, last = [], -1
    for i in range(2, len(env) - 1):
        if env[i] > 1.6 * (sum(env[max(0, i - 20):i]) / max(1, min(20, i))) and env[i] >= env[i - 1] and env[i] >= env[i + 1] and i - last > 12:
            out.append(round(i * hop / 8000, 3)); last = i
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 5 and a[1] == "musik":
        music(a[0], a[2], a[3], float(a[4]))
    elif len(a) >= 5 and a[1] == "sfx":
        sfx(a[0], a[2], a[3], float(a[4]))
    elif len(a) >= 2 and a[0] == "beats":
        print(beats(a[1]))
    else:
        print(__doc__)
