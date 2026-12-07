"""Lokalt och gratis: faster-whisper (om installerat) för transkribering, Claude Code-CLI som agent."""
from __future__ import annotations
import shutil
from . import register
from .base import Provider, ProviderError, Word


@register("local")
class Local(Provider):
    key_name = ""
    functions = {"stt"}

    @classmethod
    def ready(cls):
        try:
            import faster_whisper  # noqa: F401
            return True
        except ImportError:
            return False

    def stt(self, audio_path, lang=""):
        from faster_whisper import WhisperModel
        m = WhisperModel(self.model or "small", compute_type="int8")
        segs, _ = m.transcribe(audio_path, language=lang or None, word_timestamps=True)
        return [Word(w.word.strip(), w.start, w.end) for s in segs for w in (s.words or [])]


@register("claude-cli")
class ClaudeCLI(Provider):
    key_name = ""
    functions = {"agent"}

    @classmethod
    def ready(cls):
        return shutil.which("claude") is not None
