"""OpenAI: text/syn, Whisper (ordtider), TTS, bild."""
from __future__ import annotations
import base64
from pathlib import Path
import httpx
from . import register
from .base import Provider, ProviderError, Word, b64file

BASE = "https://api.openai.com/v1"


@register("openai")
class OpenAI(Provider):
    key_name = "OPENAI_API_KEY"
    functions = {"text", "vision", "oversatt", "domare", "stt", "tts", "bild"}

    def default_model(self):
        return "gpt-5"

    def _h(self):
        return {"Authorization": f"Bearer {self.key}"}

    def text(self, prompt, system="", images=(), max_tokens=4000, json_mode=False):
        content = [{"type": "text", "text": prompt}]
        for im in images:
            mt, b = b64file(im)
            content.append({"type": "image_url", "image_url": {"url": f"data:{mt};base64,{b}"}})
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": content}]
        body = {"model": self.model, "messages": msgs}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        r = httpx.post(f"{BASE}/chat/completions", headers=self._h(), json=body, timeout=300)
        if r.status_code >= 400:
            raise ProviderError(f"OpenAI {r.status_code}: {r.text[:300]}")
        return r.json()["choices"][0]["message"]["content"]

    def stt(self, audio_path, lang=""):
        with open(audio_path, "rb") as f:
            data = {"model": "whisper-1", "response_format": "verbose_json", "timestamp_granularities[]": "word"}
            if lang:
                data["language"] = lang
            r = httpx.post(f"{BASE}/audio/transcriptions", headers=self._h(), data=data,
                           files={"file": (Path(audio_path).name, f)}, timeout=600)
        if r.status_code >= 400:
            raise ProviderError(f"OpenAI whisper {r.status_code}: {r.text[:300]}")
        return [Word(w["word"], w["start"], w["end"]) for w in r.json().get("words", [])]

    def tts(self, text, voice="", lang=""):
        r = httpx.post(f"{BASE}/audio/speech", headers=self._h(),
                       json={"model": "gpt-4o-mini-tts", "voice": voice or "alloy", "input": text, "response_format": "mp3"}, timeout=300)
        if r.status_code >= 400:
            raise ProviderError(f"OpenAI tts {r.status_code}: {r.text[:300]}")
        return r.content, None

    def image(self, prompt, refs=(), aspect="4:5", n=1):
        size = {"4:5": "1024x1536", "9:16": "1024x1536", "1:1": "1024x1024", "16:9": "1536x1024"}.get(aspect, "1024x1536")
        if refs:
            files = [("image[]", (Path(p).name, open(p, "rb"))) for p in refs]
            r = httpx.post(f"{BASE}/images/edits", headers=self._h(), data={"model": "gpt-image-1", "prompt": prompt, "n": n, "size": size},
                           files=files, timeout=600)
        else:
            r = httpx.post(f"{BASE}/images/generations", headers=self._h(),
                           json={"model": "gpt-image-1", "prompt": prompt, "n": n, "size": size}, timeout=600)
        if r.status_code >= 400:
            raise ProviderError(f"OpenAI image {r.status_code}: {r.text[:300]}")
        return [base64.b64decode(d["b64_json"]) for d in r.json()["data"]]
