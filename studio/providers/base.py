from __future__ import annotations
import base64, mimetypes
from dataclasses import dataclass
from pathlib import Path
from ..config import get_key


class ProviderError(RuntimeError):
    pass


@dataclass
class Word:
    text: str
    start: float
    end: float


def b64file(path: str | Path) -> tuple[str, str]:
    p = Path(path)
    mt = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    return mt, base64.b64encode(p.read_bytes()).decode()


class Provider:
    """Basklass. Underklasser sätter functions (set) och key_name och implementerar det de klarar."""
    name = "base"
    key_name = ""
    functions: set[str] = set()

    def __init__(self, model: str = ""):
        self.model = model or self.default_model()

    def default_model(self) -> str:
        return ""

    @classmethod
    def ready(cls) -> bool:
        return bool(get_key(cls.key_name)) if cls.key_name else True

    @property
    def key(self) -> str:
        return get_key(self.key_name)

    # --- funktioner (de som inte stöds kastar) ---
    def text(self, prompt: str, system: str = "", images: list = (), max_tokens: int = 4000, json_mode: bool = False) -> str:
        raise ProviderError(f"{self.name} klarar inte text")

    def watch_video(self, video_path: str, prompt: str, system: str = "") -> str:
        raise ProviderError(f"{self.name} klarar inte video")

    def tts(self, text: str, voice: str = "", lang: str = "") -> tuple[bytes, list[Word] | None]:
        """Returnerar (mp3-bytes, ordtider eller None)."""
        raise ProviderError(f"{self.name} klarar inte tts")

    def stt(self, audio_path: str, lang: str = "") -> list[Word]:
        raise ProviderError(f"{self.name} klarar inte stt")

    def music(self, prompt: str, seconds: float) -> bytes:
        raise ProviderError(f"{self.name} klarar inte musik")

    def sfx(self, prompt: str, seconds: float) -> bytes:
        raise ProviderError(f"{self.name} klarar inte sfx")

    def image(self, prompt: str, refs: list[str] = (), aspect: str = "4:5", n: int = 1) -> list[bytes]:
        raise ProviderError(f"{self.name} klarar inte bild")

    def voices(self) -> list[dict]:
        return []

    def credits(self) -> dict:
        return {}

    def cost_estimate(self, function: str, amount: float = 1) -> str:
        return "okänd"
