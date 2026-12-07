"""Kie.ai: bildgenerering (Nano Banana) och Gemini-video via Kies marknads-API (createTask / recordInfo).
Obs: Kies API ändras; endpoints här följer deras publika "Market"-dokumentation och kan behöva justeras."""
from __future__ import annotations
import time
import httpx
from . import register
from .base import Provider, ProviderError

BASE = "https://api.kie.ai/api/v1"


@register("kie")
class Kie(Provider):
    key_name = "KIE_API_KEY"
    functions = {"bild"}

    def default_model(self):
        return "google/nano-banana-pro"

    def _h(self):
        return {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}

    def _task(self, model, inp):
        r = httpx.post(f"{BASE}/jobs/createTask", headers=self._h(), json={"model": model, "input": inp}, timeout=120)
        if r.status_code >= 400:
            raise ProviderError(f"Kie {r.status_code}: {r.text[:300]}")
        tid = r.json().get("data", {}).get("taskId")
        if not tid:
            raise ProviderError(f"Kie: inget taskId: {r.text[:300]}")
        for _ in range(180):
            time.sleep(3)
            s = httpx.get(f"{BASE}/jobs/recordInfo", headers=self._h(), params={"taskId": tid}, timeout=60).json().get("data", {})
            st = s.get("state")
            if st == "success":
                import json as _j
                res = s.get("resultJson")
                return _j.loads(res) if isinstance(res, str) else res
            if st in ("fail", "failed"):
                raise ProviderError(f"Kie misslyckades: {s.get('failMsg')}")
        raise ProviderError("Kie: tidsgräns")

    def image(self, prompt, refs=(), aspect="4:5", n=1):
        out = []
        for _ in range(n):
            inp = {"prompt": prompt, "image_size": aspect.replace(":", ":"), "output_format": "png"}
            if refs:
                inp["image_urls"] = [p for p in refs if str(p).startswith("http")]
            res = self._task(self.model, inp)
            for url in res.get("resultUrls", []):
                out.append(httpx.get(url, timeout=120).content)
        if not out:
            raise ProviderError("Kie gav ingen bild")
        return out

    def credits(self):
        r = httpx.get(f"{BASE}/chat/credit", headers=self._h(), timeout=60)
        if r.status_code >= 400:
            raise ProviderError(f"Kie {r.status_code}")
        return {"credits": r.json().get("data")}
