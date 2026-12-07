"""Domare för statics: syn-modellen jämför bilden med de riktiga produktfotona, prompten och reglerna. ~1 anrop per bild.
python -m studio.statics.qa <KOD> [V1 ...]"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from ..config import HOME
from ..workspace import batch_dir, exports, add_note, notes, update_note
from .. import providers as P


def judge(kod: str, image: Path, variant: dict, refs: list[str], facts: list[str]) -> dict:
    rules_p = HOME / "regler" / "annonsregler.md"
    rules = rules_p.read_text()[:6000] if rules_p.exists() else ""
    prompt = (f"Första bilden är en genererad annonsbild. {'De följande bilderna är VÅRA riktiga produktfoton (facit).' if refs else ''}\n"
              f"Briefen/prompten: {variant.get('prompt','')}\nBilden måste visa: {variant.get('intent','')}\n"
              + (f"Flagga inte: {'; '.join(facts)}\n" if facts else "") +
              "Bedöm: realism (ser det ut som ett riktigt foto?), product_match (ser produkten ut exakt som facit: form, färg, antal, etikett?), "
              "brief_match (gör bilden det briefen säger?), ai_fel (händer, fingrar, smält text, omöjliga föremål), trovärdighet. "
              f"Husregler (kortfattat): {rules[:3000]}\n"
              'Svara med JSON: {"poang": 0-100, "realism": 0-10, "product_match": 0-10, "brief_match": 0-10, "fel": ["konkret fel 1", ...], "kommentar": "..."}')
    out = P.get("domare").text(prompt, images=[str(image)] + refs, json_mode=True)
    m = re.search(r"\{.*\}", out, re.S)
    return json.loads(m.group(0)) if m else {"poang": 0, "fel": ["domaren gav inget JSON"], "kommentar": out[:300]}


def check(kod: str, variants: list[str] | None = None, write_notes: bool = True) -> dict:
    d = batch_dir(kod, "static")
    job = json.loads((d / "job.json").read_text())
    refs = [str(d / p) for p in job.get("images", []) if (d / p).exists()]
    res = {}
    for var, vs in exports(kod, "static").items():
        if variants and var not in variants:
            continue
        fil = vs[-1]["fil"]
        r = judge(kod, d / "Exports" / fil, job["varianter"].get(var, {}), refs, job.get("qa_facts", []))
        res[var] = r
        print(f"{var} {fil}: {r.get('poang')}/100  realism {r.get('realism')} produkt {r.get('product_match')} brief {r.get('brief_match')}")
        for f in r.get("fel", []):
            print(f"   - {f}")
        if write_notes:
            for n in notes(kod, "static"):
                if n["fil"] == fil and n.get("av") == "QA" and n["status"] == "open":
                    update_note(kod, n["id"], lab="static", status="done")
            for f in r.get("fel", []):
                add_note(kod, fil, f"[domare] {f}", lab="static", av="QA")
    return res


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2:] or None)
