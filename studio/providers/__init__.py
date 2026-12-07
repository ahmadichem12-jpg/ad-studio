"""Pluggbara AI-leverantörer. Vilken som gör vad styrs av settings.json["modeller"] (byt i Inställningar).

Funktioner: text, vision, video_watch, oversatt, tts, stt, musik, sfx, bild, domare, agent.
Användning:  from studio import providers as P;  P.text("skriv en hook")  /  P.get("tts").tts(...)
"""
from __future__ import annotations
from ..config import load_settings, get_key
from .base import Provider, ProviderError, Word

_REG: dict[str, type] = {}


def register(name: str):
    def deco(cls):
        _REG[name] = cls
        cls.name = name
        return cls
    return deco


def _load_all():
    if _REG:
        return
    from . import anthropic_llm, gemini, openai_llm, elevenlabs, kie, local  # noqa: F401


def available() -> dict:
    """Leverantörer, vilka funktioner de klarar och om nyckeln finns."""
    _load_all()
    return {n: {"funktioner": sorted(c.functions), "nyckel": c.key_name, "klar": c.ready()} for n, c in _REG.items()}


def get(function: str, provider: str = "", model: str = "") -> Provider:
    """Leverantören som är inställd för en funktion, med sin modell."""
    _load_all()
    cfg = load_settings()["modeller"].get(function, {})
    name = provider or cfg.get("provider", "")
    model = model or cfg.get("model", "")
    if name == "auto":
        # första leverantör som klarar funktionen och har nyckel; lokalt (gratis) först
        for cand in ["local", "elevenlabs", "openai", "gemini", "anthropic", "kie"]:
            c = _REG.get(cand)
            if c and function in c.functions and c.ready():
                return c(model)
        raise ProviderError(f"ingen leverantör klarar '{function}' (saknas nyckel?)")
    if name not in _REG:
        raise ProviderError(f"okänd leverantör '{name}' för {function}")
    cls = _REG[name]
    if function not in cls.functions:
        raise ProviderError(f"{name} klarar inte '{function}' (klarar: {', '.join(sorted(cls.functions))})")
    if not cls.ready():
        raise ProviderError(f"{name} saknar nyckel ({cls.key_name}). Lägg in den i Inställningar.")
    return cls(model)


def text(prompt: str, system: str = "", images: list | None = None, function: str = "text", **kw) -> str:
    return get(function).text(prompt, system=system, images=images or [], **kw)


def credits() -> dict:
    _load_all()
    out = {}
    for n, c in _REG.items():
        if c.ready():
            try:
                out[n] = c("").credits()
            except Exception as e:  # noqa: BLE001
                out[n] = {"fel": str(e)[:200]}
        else:
            out[n] = None
    return out
