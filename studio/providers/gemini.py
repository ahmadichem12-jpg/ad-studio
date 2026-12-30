"""Google Gemini: text, syn, video (Files API), bildgenerering."""
from __future__ import annotations
import base64, mimetypes, time
from pathlib import Path
import httpx
from . import register
from .base import Provider, ProviderError, b64file

BASE = "https://generativelanguage.googleapis.com"
NEDLAGDA = {"gemini-2.5-pro": "gemini-3.8-flash"}   # gamla namn i sparade inställningar -> Googles ersättare


@register("gemini")
class Gemini(Provider):
    key_name = "GEMINI_API_KEY"
    functions = {"text", "vision", "video_watch", "oversatt", "domare", "bild"}

    def default_model(self):
        return "gemini-3.8-flash"

    def _gen(self, model, parts, system="", json_mode=False, image_out=False):
        model = NEDLAGDA.get(model, model)
        body = {"contents": [{"role": "user", "parts": parts}]}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if json_mode:
            body["generationConfig"] = {"responseMimeType": "application/json"}
        if image_out:
            body["generationConfig"] = {"responseModalities": ["IMAGE", "TEXT"]}
        r = httpx.post(f"{BASE}/v1beta/models/{model}:generateContent", params={"key": self.key}, json=body, timeout=600)
        if r.status_code >= 400:
            raise ProviderError(f"Gemini {r.status_code}: {r.text[:300]}")
        return r.json()

    def text(self, prompt, system="", images=(), max_tokens=4000, json_mode=False):
        parts = []
        for im in images:
            mt, b = b64file(im)
            parts.append({"inlineData": {"mimeType": mt, "data": b}})
        parts.append({"text": prompt})
        j = self._gen(self.model, parts, system, json_mode)
        try:
            return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError):
            raise ProviderError(f"Gemini gav inget svar: {str(j)[:300]}")

    def upload(self, path: str) -> dict:
        p = Path(path)
        mt = mimetypes.guess_type(p.name)[0] or "video/mp4"
        size = p.stat().st_size
        r = httpx.post(f"{BASE}/upload/v1beta/files", params={"key": self.key},
                       headers={"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                                "X-Goog-Upload-Header-Content-Length": str(size),
                                "X-Goog-Upload-Header-Content-Type": mt, "Content-Type": "application/json"},
                       json={"file": {"display_name": p.name}}, timeout=60)
        if r.status_code >= 400:
            raise ProviderError(f"Gemini upload {r.status_code}: {r.text[:300]}")
        url = r.headers["x-goog-upload-url"]
        with p.open("rb") as f:
            r2 = httpx.post(url, headers={"X-Goog-Upload-Command": "upload, finalize", "X-Goog-Upload-Offset": "0",
                                          "Content-Length": str(size)}, content=f.read(), timeout=600)
        info = r2.json()["file"]
        for _ in range(120):
            if info.get("state") == "ACTIVE":
                return info
            time.sleep(2)
            info = httpx.get(f"{BASE}/v1beta/{info['name']}", params={"key": self.key}, timeout=30).json()
        raise ProviderError("Gemini: filen blev aldrig ACTIVE")

    def watch_video(self, video_path, prompt, system=""):
        info = self.upload(video_path)
        parts = [{"fileData": {"mimeType": info["mimeType"], "fileUri": info["uri"]}}, {"text": prompt}]
        j = self._gen(self.model, parts, system)
        try:
            httpx.delete(f"{BASE}/v1beta/{info['name']}", params={"key": self.key}, timeout=30)
        except Exception:  # noqa: BLE001
            pass
        return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])

    def image(self, prompt, refs=(), aspect="4:5", n=1):
        model = self.model if "image" in self.model else "gemini-2.5-flash-image"
        out = []
        for _ in range(n):
            parts = []
            for im in refs:
                mt, b = b64file(im)
                parts.append({"inlineData": {"mimeType": mt, "data": b}})
            parts.append({"text": f"{prompt}\n\nBildformat: {aspect}."})
            j = self._gen(model, parts, image_out=True)
            for p in j.get("candidates", [{}])[0].get("content", {}).get("parts", []):
                if "inlineData" in p:
                    out.append(base64.b64decode(p["inlineData"]["data"]))
        if not out:
            raise ProviderError("Gemini gav ingen bild")
        return out

    def credits(self):
        return {"info": "Google fakturerar per anrop; se aistudio.google.com"}
