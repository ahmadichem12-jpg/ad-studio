"""ElevenLabs: röst med ordtider, transkribering (Scribe), musik, ljudeffekter, saldo."""
from __future__ import annotations
import base64, re
from pathlib import Path
import httpx
from . import register
from .base import Provider, ProviderError, Word

BASE = "https://api.elevenlabs.io/v1"


@register("elevenlabs")
class ElevenLabs(Provider):
    key_name = "ELEVENLABS_API_KEY"
    functions = {"tts", "stt", "musik", "sfx"}

    def default_model(self):
        return "eleven_multilingual_v2"

    def _h(self):
        return {"xi-api-key": self.key}

    def voices(self):
        r = httpx.get(f"{BASE}/voices", headers=self._h(), timeout=60)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs {r.status_code}: {r.text[:300]}")
        return [{"id": v["voice_id"], "namn": v["name"], "labels": v.get("labels", {})} for v in r.json().get("voices", [])]

    def tts(self, text, voice="", lang=""):
        if not voice:
            vs = self.voices()
            if not vs:
                raise ProviderError("inga röster på kontot")
            voice = vs[0]["id"]
        body = {"text": text, "model_id": self.model or "eleven_multilingual_v2"}
        if lang and "v2_5" in body["model_id"]:
            body["language_code"] = lang
        r = httpx.post(f"{BASE}/text-to-speech/{voice}/with-timestamps", headers=self._h(), json=body,
                       params={"output_format": "mp3_44100_128"}, timeout=300)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs tts {r.status_code}: {r.text[:300]}")
        j = r.json()
        audio = base64.b64decode(j["audio_base64"])
        al = j.get("alignment") or j.get("normalized_alignment")
        words = None
        if al:
            words = _chars_to_words(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"])
        return audio, words

    def stt(self, audio_path, lang=""):
        with open(audio_path, "rb") as f:
            data = {"model_id": "scribe_v1", "timestamps_granularity": "word"}
            if lang:
                data["language_code"] = lang
            r = httpx.post(f"{BASE}/speech-to-text", headers=self._h(), data=data, files={"file": (Path(audio_path).name, f)}, timeout=600)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs stt {r.status_code}: {r.text[:300]}")
        return [Word(w["text"], w["start"], w["end"]) for w in r.json().get("words", []) if w.get("type", "word") == "word"]

    def music(self, prompt, seconds):
        r = httpx.post(f"{BASE}/music", headers=self._h(), json={"prompt": prompt, "music_length_ms": int(seconds * 1000)}, timeout=600)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs music {r.status_code}: {r.text[:300]}")
        return r.content

    def sfx(self, prompt, seconds):
        r = httpx.post(f"{BASE}/sound-generation", headers=self._h(),
                       json={"text": prompt, "duration_seconds": max(0.5, min(22, seconds))}, timeout=300)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs sfx {r.status_code}: {r.text[:300]}")
        return r.content

    def credits(self):
        r = httpx.get(f"{BASE}/user/subscription", headers=self._h(), timeout=60)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs {r.status_code}")
        j = r.json()
        return {"tecken_kvar": j.get("character_limit", 0) - j.get("character_count", 0),
                "tecken_gräns": j.get("character_limit"), "plan": j.get("tier")}

    # ---- röstdesign (Characters: förslag A/B/C, välj en, spara) ----
    def voice_design(self, description: str, text: str = "", model_id: str = "eleven_ttv_v3") -> list[dict]:
        """Tre röstförslag från en beskrivning. Returnerar [{generated_voice_id, mp3 (bytes), sekunder}]."""
        body = {"voice_description": description[:1000], "model_id": model_id}
        if text and len(text) >= 100:
            body["text"] = text[:1000]
        else:
            body["auto_generate_text"] = True
        r = httpx.post(f"{BASE}/text-to-voice/design", headers=self._h(), json=body, timeout=300)
        if r.status_code == 404:  # äldre namn på samma endpoint
            r = httpx.post(f"{BASE}/text-to-voice/create-previews", headers=self._h(), json=body, timeout=300)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs voice design {r.status_code}: {r.text[:300]}")
        out = []
        for p in r.json().get("previews", []):
            out.append({"generated_voice_id": p.get("generated_voice_id"), "mp3": base64.b64decode(p.get("audio_base_64", "")), "sekunder": p.get("duration_secs")})
        if not out:
            raise ProviderError("ElevenLabs gav inga röstförslag")
        return out

    def voice_create(self, generated_voice_id: str, name: str, description: str) -> str:
        """Spara ett röstförslag som en riktig röst på kontot. Returnerar voice_id."""
        body = {"voice_name": name[:100], "voice_description": description[:1000], "generated_voice_id": generated_voice_id}
        r = httpx.post(f"{BASE}/text-to-voice", headers=self._h(), json=body, timeout=120)
        if r.status_code == 404:
            r = httpx.post(f"{BASE}/text-to-voice/create-voice-from-preview", headers=self._h(), json=body, timeout=120)
        if r.status_code >= 400:
            raise ProviderError(f"ElevenLabs spara röst {r.status_code}: {r.text[:300]}")
        return r.json().get("voice_id", "")

    def cost_estimate(self, function, amount=1):
        return {"tts": f"ca {int(amount)} credits (1 per tecken)", "musik": "ca 1 000 credits per låt",
                "sfx": "ca 100 credits per effekt"}.get(function, "okänd")


def _chars_to_words(chars, starts, ends):
    words, cur, s, e = [], "", None, None
    for ch, st, en in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                words.append(Word(cur, s, e))
                cur, s = "", None
            continue
        if s is None:
            s = st
        cur += ch
        e = en
    if cur:
        words.append(Word(cur, s, e))
    return words
