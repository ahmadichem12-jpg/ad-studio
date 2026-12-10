from __future__ import annotations
import httpx
from . import register
from .base import Provider, ProviderError, b64file

API = "https://api.anthropic.com/v1/messages"


@register("anthropic")
class Anthropic(Provider):
    key_name = "ANTHROPIC_API_KEY"
    functions = {"text", "vision", "oversatt", "domare", "agent"}

    def default_model(self):
        return "claude-sonnet-5-5"

    def text(self, prompt, system="", images=(), max_tokens=4000, json_mode=False):
        content = []
        for im in images:
            mt, b = b64file(im)
            content.append({"type": "image", "source": {"type": "base64", "media_type": mt, "data": b}})
        content.append({"type": "text", "text": prompt + ("\n\nSvara med enbart giltig JSON." if json_mode else "")})
        body = {"model": self.model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": content}]}
        if system:
            body["system"] = system
        r = httpx.post(API, json=body, timeout=300,
                       headers={"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        if r.status_code >= 400:
            raise ProviderError(f"Anthropic {r.status_code}: {r.text[:300]}")
        return "".join(p.get("text", "") for p in r.json()["content"] if p["type"] == "text")

    def credits(self):
        return {"info": "Anthropic visar inte saldo via API; se console.anthropic.com"}
