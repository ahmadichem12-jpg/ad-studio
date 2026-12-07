"""Titta på en video på riktigt. Lägen: describe (sekund för sekund), review (PASS/FAIL mot reglerna), ad (andras annonser).
Gemini ser hela videon (bild + ljud). Saknas Gemini: kontaktark + transkript till syn-modellen (Claude/OpenAI).
python -m studio.video.watch <KOD> <Exports/fil.mp4 eller sökväg/länk> [--mode review] [--ask "fråga"] [--local-only]"""
from __future__ import annotations
import hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path
from ..config import HOME, load_settings
from ..workspace import batch_dir, add_note, notes, update_note
from .. import providers as P
from .probe import contact_sheet, duration, extract_audio

PROMPTS = {
    "describe": "Beskriv videon sekund för sekund: vad som händer, kamerarörelse, allt tal ord för ord (och språk), musik/ljud, all text i bild (ordagrant), och alla AI-fel eller konstigheter (händer, produkter som byter form, smält text). Skriv på svenska, som en tabell per sekund följd av en sammanfattning.",
    "review": "Du granskar en videoannons mot husreglerna nedan. Gå igenom: (1) matchar varje klipp det som sägs just då, (2) täcker text ansikte eller produkt, (3) klipps rösten av eller finns död luft, (4) ser det native ut, (5) läses captions rätt, i rätt språk, (6) AI-fel. Ge först en lista med PASS/FAIL per regel med tidpunkt (format: 'FAIL 00:12 ...' eller 'PASS ...'), sedan de 3 viktigaste förbättringarna. Svara på svenska.\n\nHUSREGLER:\n{rules}",
    "ad": "Analysera annonsen som en kreativ strateg: hook (första 3 sekunderna, ordagrant), format, struktur slag för slag (problem, produktintro, mekanism, bevis, erbjudande, CTA) med tidpunkter, all text i bild och allt tal ordagrant, ljud/musik, CTA, målgrupp och awareness-nivå, och varför den fungerar. Svara på svenska.",
}


def _rules() -> str:
    p = HOME / "regler" / "annonsregler.md"
    return p.read_text() if p.exists() else "(inga regler skrivna ännu: regler/annonsregler.md)"


def fetch(url: str, out_dir: Path) -> Path:
    """Sidlänk (YouTube/TikTok/Instagram) med yt-dlp i max 720p, direktlänk som den är."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if re.search(r"\.(mp4|mov|webm)(\?|$)", url):
        import httpx
        p = out_dir / ("video" + re.search(r"\.(mp4|mov|webm)", url).group(0))
        p.write_bytes(httpx.get(url, follow_redirects=True, timeout=300).content)
        return p
    p = out_dir / "video.mp4"
    subprocess.run(["yt-dlp", "-f", "bv*[height<=720]+ba/b[height<=720]", "--merge-output-format", "mp4", "-o", str(p), url], check=True)
    return p


def watch(video: str, mode: str = "describe", ask: str = "", local_only: bool = False, no_cache: bool = False) -> str:
    vp = Path(video)
    if str(video).startswith("http"):
        vp = fetch(video, HOME / ".cache" / hashlib.md5(video.encode()).hexdigest()[:10])
    out = vp.with_suffix(f".watch-{mode}.md")
    stamp = f"{vp.stat().st_mtime}:{ask}"
    if out.exists() and not no_cache and out.read_text().startswith(f"<!-- {stamp} -->"):
        return out.read_text()
    prompt = PROMPTS[mode].replace("{rules}", _rules())
    if ask:
        prompt += f"\n\nSvara också särskilt på: {ask}"
    system = "Du är en noggrann videogranskare för annonser. Hitta aldrig på: säger du att något syns eller hörs ska det finnas i videon."
    text = ""
    used = ""
    if not local_only:
        try:
            prov = P.get("video_watch")
            text = prov.watch_video(str(vp), prompt, system)
            used = f"{prov.name} {prov.model} (hela videon)"
        except Exception as e:  # noqa: BLE001
            print(f"(video-modell ej tillgänglig: {str(e)[:150]}; använder kontaktark)")
    sheet = vp.with_suffix(".frames.jpg")
    contact_sheet(vp, sheet, fps=2, cols=6, width=200)
    transcript = ""
    try:
        wav = vp.with_suffix(".wav")
        extract_audio(vp, wav)
        ws = P.get("stt").stt(str(wav))
        transcript = " ".join(w.text for w in ws)
        wav.unlink(missing_ok=True)
    except Exception as e:  # noqa: BLE001
        transcript = f"(ingen transkribering: {str(e)[:100]})"
    if not text:
        d = duration(vp)
        p2 = (f"Kontaktarket visar 2 bildrutor per sekund av en {d:.1f} s lång video, radvis, med tidsstämpel i hörnet. "
              f"Transkript: \"{transcript}\".\n\n{prompt}")
        prov = P.get("vision")
        text = prov.text(p2, system=system, images=[str(sheet)])
        used = f"{prov.name} {prov.model} (kontaktark + transkript)"
    md = f"<!-- {stamp} -->\n# {vp.name} · {mode}\nKälla: {used}\n\n{text}\n\n## Transkript\n{transcript}\n"
    out.write_text(md)
    return md


def review_to_notes(kod: str, fil: str, md: str) -> int:
    """FAIL-rader från en granskning -> anteckningar i appen (av = Gemini/granskning)."""
    n = 0
    for m in re.finditer(r"FAIL\s*\(?(\d{1,2}):(\d{2})\)?[:\s-]*(.+)", md):
        sek = int(m.group(1)) * 60 + int(m.group(2))
        add_note(kod, fil, "[granskning] " + m.group(3).strip()[:300], sekund=sek, av="granskning")
        n += 1
    return n


if __name__ == "__main__":
    a = sys.argv[1:]
    mode = a[a.index("--mode") + 1] if "--mode" in a else "describe"
    ask = a[a.index("--ask") + 1] if "--ask" in a else ""
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--mode", "--ask"))]
    kod, fil = (pos[0], pos[1]) if len(pos) >= 2 else ("", pos[0])
    path = str(batch_dir(kod) / "Exports" / fil) if kod and not fil.startswith(("http", "/")) and not Path(fil).exists() else fil
    md = watch(path, mode, ask, "--local-only" in a, "--no-cache" in a)
    print(md)
    if kod and mode == "review":
        print(f"\n{review_to_notes(kod, Path(path).name, md)} anteckningar lagda i appen")
