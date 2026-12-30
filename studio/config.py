"""Sökvägar, inställningar och nycklar.

Allt ligger i en arbetsyta (STUDIO_HOME, standard ~/Studio):
  regler/      husregler (markdown)           skills/      arbetsflöden (SKILL.md + references/)
  produkter/   produktprofiler <tagg>.md      research/    <tagg>/voc.md m.m.
  guldmanus/   bästa manus per tagg           edits/       videobatcher
  statics/     static-batcher                 fonts/       typsnitt
  settings.json  modell per funktion, språk   .env         API-nycklar (läses aldrig ut i API:t)
  users.json   vem som får göra vad
"""
from __future__ import annotations
import json, os
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / "Studio")).expanduser()
PKG_DIR = Path(__file__).resolve().parent
ROOT_DIR = PKG_DIR.parent
TEMPLATE_DIR = ROOT_DIR / "workspace-template"
WEB_DIR = ROOT_DIR / "web"

DEFAULT_SETTINGS = {
    "sprak": "sv",                       # UI-språk: sv, en, no, da, de
    "studio_namn": "Studio",
    "bas_url": "http://localhost:8766",
    "standard_marknad": "sv",            # språk som manus skrivs på om inget annat sägs
    "format": {"w": 1080, "h": 1920, "fps": 30},
    # Vilken leverantör/modell som gör vad. Byt fritt i Inställningar.
    "modeller": {
        "text":        {"provider": "anthropic",  "model": "claude-sonnet-5-5"},
        "vision":      {"provider": "anthropic",  "model": "claude-sonnet-5-5"},
        "video_watch": {"provider": "gemini",     "model": "gemini-3.8-flash"},
        "oversatt":    {"provider": "anthropic",  "model": "claude-sonnet-5-5"},
        "tts":         {"provider": "elevenlabs", "model": "eleven_multilingual_v2"},
        "stt":         {"provider": "auto",       "model": ""},
        "musik":       {"provider": "elevenlabs", "model": ""},
        "sfx":         {"provider": "elevenlabs", "model": ""},
        "bild":        {"provider": "gemini",     "model": "gemini-2.5-flash-image"},
        "domare":      {"provider": "anthropic",  "model": "claude-sonnet-5-5"},
        "agent":       {"provider": "claude-cli", "model": "opus"},
    },
    "captions": {"style": "box", "size": 60, "y": 0.70, "max_chars": 22, "font": "Inter-Bold"},
    "safe_zone": {"top": 0.14, "bottom": 0.22},
    "qa": {"max_tystnad": 0.35, "mal_lufs": -16.0},
    "publicering": {"webhook": "", "notion_database_id": ""},
}


def ensure_home() -> Path:
    """Skapa arbetsytan från mallen om den saknas."""
    HOME.mkdir(parents=True, exist_ok=True)
    for sub in ["regler", "skills", "produkter", "research", "guldmanus", "edits", "statics",
                "fonts", "music", "publicerat", "jobs", "tasks", ".trash"]:
        (HOME / sub).mkdir(exist_ok=True)
    if TEMPLATE_DIR.exists():
        import shutil
        for src in TEMPLATE_DIR.rglob("*"):
            rel = src.relative_to(TEMPLATE_DIR)
            dst = HOME / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            elif not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    if not (HOME / "settings.json").exists():
        save_settings(DEFAULT_SETTINGS)
    if not (HOME / "users.json").exists():
        (HOME / "users.json").write_text(json.dumps({
            "owner": {"token": os.environ.get("STUDIO_TOKEN", ""), "role": "owner", "brands": None,
                      "tjanster": ["alla"]}
        }, indent=2, ensure_ascii=False))
    return HOME


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings() -> dict:
    p = HOME / "settings.json"
    if p.exists():
        try:
            return _deep_merge(DEFAULT_SETTINGS, json.loads(p.read_text()))
        except json.JSONDecodeError:
            pass
    return dict(DEFAULT_SETTINGS)


def save_settings(s: dict) -> None:
    (HOME / "settings.json").write_text(json.dumps(s, indent=2, ensure_ascii=False))


# ---- nycklar (.env i arbetsytan, miljövariabler går före) ----
KEY_NAMES = {
    "ANTHROPIC_API_KEY": "Anthropic (Claude)",
    "GEMINI_API_KEY": "Google Gemini",
    "OPENAI_API_KEY": "OpenAI",
    "ELEVENLABS_API_KEY": "ElevenLabs",
    "KIE_API_KEY": "Kie.ai",
    "NOTION_API_KEY": "Notion",
    "HEYGEN_API_KEY": "HeyGen",
}


def _env_file() -> Path:
    return HOME / ".env"


def load_env() -> dict:
    out = {}
    p = _env_file()
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def get_key(name: str) -> str:
    return os.environ.get(name) or load_env().get(name, "")


def set_key(name: str, value: str) -> None:
    env = load_env()
    if value:
        env[name] = value
    else:
        env.pop(name, None)
    _env_file().write_text("\n".join(f"{k}={v}" for k, v in env.items()) + "\n")
    try:
        _env_file().chmod(0o600)
    except OSError:
        pass


def keys_status() -> dict:
    """Vilka nycklar som finns, utan att visa värdena."""
    return {k: {"namn": v, "satt": bool(get_key(k))} for k, v in KEY_NAMES.items()}


def users() -> dict:
    p = HOME / "users.json"
    return json.loads(p.read_text()) if p.exists() else {}
