"""Kie.ai: ett konto för många modeller (Nano Banana för bilder, Seedance för video, m.m.).
Marknads-API: POST /api/v1/jobs/createTask {model, input} -> taskId; GET /api/v1/jobs/recordInfo?taskId -> state success|fail,
resultJson {"resultUrls": [...]}, creditsConsumed. Filer laddas upp till https://kieai.redpandaai.co/api/file-stream-upload (gratis, raderas efter 24 h).
Saldo: GET /api/v1/chat/credit. 1 credit = 0,005 USD. Dokumentation: docs.kie.ai (varje sida finns som .md)."""
from __future__ import annotations
import json, mimetypes, time
from pathlib import Path
import httpx
from . import register
from .base import Provider, ProviderError

BASE = "https://api.kie.ai/api/v1"
UPLOAD = "https://kieai.redpandaai.co/api/file-stream-upload"


@register("kie")
class Kie(Provider):
    key_name = "KIE_API_KEY"
    functions = {"bild", "video_gen"}

    def default_model(self):
        return "nano-banana-3"

    def _h(self):
        return {"Authorization": f"Bearer {self.key}"}

    # ---- råa anrop ----
    def upload(self, path: str | Path, mapp: str = "studio") -> str:
        """Ladda upp en lokal fil till Kie och få en URL som modellerna kan läsa (gäller 24 h)."""
        p = Path(path)
        mt = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        with p.open("rb") as f:
            r = httpx.post(UPLOAD, headers=self._h(), files={"file": (p.name, f, mt)},
                           data={"uploadPath": mapp, "fileName": f"{int(time.time())}-{p.name}"}, timeout=600)
        if r.status_code >= 400:
            raise ProviderError(f"Kie upload {r.status_code}: {r.text[:300]}")
        j = r.json()
        url = (j.get("data") or {}).get("downloadUrl") or (j.get("data") or {}).get("fileUrl")
        if not url:
            raise ProviderError(f"Kie upload gav ingen URL: {r.text[:300]}")
        return url

    def create_task(self, model: str, inp: dict) -> str:
        r = httpx.post(f"{BASE}/jobs/createTask", headers={**self._h(), "Content-Type": "application/json"},
                       json={"model": model, "input": inp}, timeout=120)
        j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code >= 400 or j.get("code", 200) != 200:
            raise ProviderError(f"Kie createTask {j.get('code', r.status_code)}: {j.get('msg') or r.text[:300]}")
        tid = (j.get("data") or {}).get("taskId")
        if not tid:
            raise ProviderError(f"Kie: inget taskId: {r.text[:300]}")
        return tid

    def task(self, tid: str) -> dict:
        r = httpx.get(f"{BASE}/jobs/recordInfo", headers=self._h(), params={"taskId": tid}, timeout=60)
        if r.status_code >= 400:
            raise ProviderError(f"Kie recordInfo {r.status_code}: {r.text[:300]}")
        return r.json().get("data") or {}

    def wait(self, tid: str, timeout: float = 1800, every: float = 4, log=None) -> dict:
        """Vänta på en uppgift. Returnerar hela svaret med 'urls' och 'credits' ifyllda."""
        t0 = time.time()
        while time.time() - t0 < timeout:
            s = self.task(tid)
            st = s.get("state")
            if st == "success":
                res = s.get("resultJson")
                res = json.loads(res) if isinstance(res, str) else (res or {})
                s["urls"] = res.get("resultUrls", [])
                s["credits"] = float(s.get("creditsConsumed") or 0)
                return s
            if st in ("fail", "failed"):
                raise ProviderError(f"Kie misslyckades ({s.get('failCode')}): {s.get('failMsg')}")
            if log:
                log(f"  … {st or 'väntar'} {int(time.time() - t0)} s")
            time.sleep(every)
        raise ProviderError("Kie: tidsgräns, uppgiften blev inte klar")

    def run(self, model: str, inp: dict, log=None) -> dict:
        tid = self.create_task(model, inp)
        if log:
            log(f"  Kie {model}: task {tid}")
        return self.wait(tid, log=log)

    @staticmethod
    def download(url: str, out: Path) -> Path:
        out.parent.mkdir(parents=True, exist_ok=True)
        with httpx.stream("GET", url, follow_redirects=True, timeout=600) as r:
            if r.status_code >= 400:
                raise ProviderError(f"Kie nedladdning {r.status_code}")
            with out.open("wb") as f:
                for chunk in r.iter_bytes():
                    f.write(chunk)
        return out

    # ---- Provider-gränssnittet ----
    def image(self, prompt, refs=(), aspect="4:5", n=1, resolution="1K"):
        out = []
        urls = [self.upload(p) if not str(p).startswith("http") else str(p) for p in refs]
        for _ in range(n):
            inp = {"prompt": prompt, "aspect_ratio": aspect, "resolution": resolution}
            if urls:
                inp["image_input"] = urls
            res = self.run(self.model or "nano-banana-3", inp)
            for url in res["urls"]:
                out.append(httpx.get(url, timeout=120, follow_redirects=True).content)
        if not out:
            raise ProviderError("Kie gav ingen bild")
        return out

    def credits(self):
        r = httpx.get(f"{BASE}/chat/credit", headers=self._h(), timeout=60)
        if r.status_code >= 400:
            raise ProviderError(f"Kie {r.status_code}")
        return {"credits": r.json().get("data")}
