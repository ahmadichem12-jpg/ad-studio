"""Ordtider för ett ljudavsnitt: cache (.words.json) -> STT-leverantör -> jämn fördelning av manuset (gratis fallback)."""
from __future__ import annotations
import json, re
from pathlib import Path
from ..providers.base import Word
from .. import providers as P


def words_from_cache(audio: Path) -> list[Word] | None:
    p = audio.with_suffix(audio.suffix + ".words.json")
    if p.exists():
        try:
            return [Word(**w) for w in json.loads(p.read_text())]
        except (json.JSONDecodeError, TypeError):
            return None
    return None


def save_words(audio: Path, words: list[Word]) -> None:
    audio.with_suffix(audio.suffix + ".words.json").write_text(
        json.dumps([w.__dict__ for w in words], ensure_ascii=False, indent=0))


def uniform_words(script: str, start: float, end: float) -> list[Word]:
    """Fördelar manusets ord jämnt över tiden, viktat på ordlängd. Används när ingen STT finns."""
    toks = script.split()
    if not toks:
        return []
    weights = [len(re.sub(r"[^\w]", "", t)) + 1.5 for t in toks]
    total = sum(weights)
    out, t = [], start
    for tok, wgt in zip(toks, weights):
        d = (end - start) * wgt / total
        out.append(Word(tok, round(t, 3), round(t + d * 0.9, 3)))
        t += d
    return out


def align_to_script(words: list[Word], script: str) -> list[Word]:
    """Behåll STT:ns tider men manusets stavning (captions ska vara rättstavade)."""
    toks = script.split()
    if not toks or not words:
        return words
    if len(toks) == len(words):
        return [Word(t, w.start, w.end) for t, w in zip(toks, words)]
    # olika antal: fördela manusets ord över STT-ordens tidsspann
    return uniform_words(script, words[0].start, words[-1].end)


def get_words(audio: Path, script: str, lang: str = "", allow_stt: bool = True) -> tuple[list[Word], str]:
    """Returnerar (ord, källa). Tider relativa ljudfilens början."""
    from .probe import duration, speech_bounds
    cached = words_from_cache(audio)
    if cached:
        return (align_to_script(cached, script) if script else cached), "cache"
    if allow_stt:
        try:
            prov = P.get("stt")
            ws = prov.stt(str(audio), lang)
            if ws:
                save_words(audio, ws)
                return (align_to_script(ws, script) if script else ws), prov.name
        except Exception as e:  # noqa: BLE001
            print(f"  (stt misslyckades: {str(e)[:120]}; fördelar manuset jämnt)")
    s, e = speech_bounds(audio)
    return uniform_words(script, s, e), "uniform"
