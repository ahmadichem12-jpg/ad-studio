"""Generera statics: bildmodell (Gemini/OpenAI/Kie) + best-of-N med domare + text efteråt (compose).
python -m studio.statics.generate <KOD> --cost | [V1 V2] [--best 3]"""
from __future__ import annotations
import json, sys
from pathlib import Path
from ..workspace import batch_dir, next_version, write_laget, add_note
from .. import providers as P
from .compose import compose
from .qa import judge

COST = {"gemini": 4, "openai": 8, "kie": 18}  # ungefärliga credits/öre-ekvivalenter per bild, visas bara som uppskattning


def cost(kod: str, variants: list[str] | None = None) -> dict:
    d = batch_dir(kod, "static")
    job = json.loads((d / "job.json").read_text())
    vs = variants or list(job["varianter"])
    best = int(job.get("best", 1))
    prov = P.get("bild", job.get("provider", ""), job.get("model", ""))
    per = COST.get(prov.name, 5)
    return {"leverantor": prov.name, "modell": prov.model, "varianter": vs, "best_of": best,
            "bilder": len(vs) * best, "uppskattning": f"ca {len(vs) * best * per} credits + {len(vs) * (1 if best > 1 else 0)} för domaren"}


def generate(kod: str, variants: list[str] | None = None, best: int | None = None) -> list[Path]:
    d = batch_dir(kod, "static")
    job = json.loads((d / "job.json").read_text())
    vs = variants or list(job["varianter"])
    best = best or int(job.get("best", 1))
    prov = P.get("bild", job.get("provider", ""), job.get("model", ""))
    refs = [str(d / p) for p in job.get("images", []) if (d / p).exists()]
    out_files = []
    (d / "photos" / "cand").mkdir(parents=True, exist_ok=True)
    for var in vs:
        v = job["varianter"][var]
        prompt = v["prompt"]
        if v.get("base") and (d / v["base"]).exists():
            prompt = ("Redigera BARA den första bilden: behåll den som ett riktigt mobilfoto (vinkel, korn, färger, ljus, föremål). "
                      + prompt)
            vrefs = [str(d / v["base"])] + refs
        else:
            vrefs = refs
        if refs:
            prompt += " Den sista referensbilden visar vår exakta produkt: återge den exakt (form, färg, etikett, antal)."
        prompt += " Ingen text, inga logotyper, ingen vattenstämpel i bilden."
        print(f"== {var}: {best} bild(er) med {prov.name}/{prov.model}")
        cands = []
        for i in range(best):
            imgs = prov.image(prompt, vrefs, job.get("aspect", "4:5"), 1)
            p = d / "photos" / "cand" / f"{var}_{next_version(kod, var, 'static')}_{i}.png"
            p.write_bytes(imgs[0])
            cands.append(p)
            print(f"   kandidat {p.name}")
        winner, score, notes = cands[0], None, []
        if len(cands) > 1 or True:
            try:
                scored = [(judge(kod, c, v, refs, job.get("qa_facts", [])), c) for c in cands]
                scored.sort(key=lambda x: -x[0]["poang"])
                (d / "photos" / ".gen-log.jsonl").open("a").write(json.dumps({"var": var, "kandidater": [{"fil": c.name, **s} for s, c in scored]}, ensure_ascii=False) + "\n")
                best_s, winner = scored[0]
                score, notes = best_s["poang"], best_s.get("fel", [])
                print(f"   domaren: vinnare {winner.name} ({score}/100)")
            except Exception as e:  # noqa: BLE001
                print(f"   (domaren ej tillgänglig: {str(e)[:120]})")
        ver = next_version(kod, var, "static")
        photo = d / "photos" / f"{var}_v{ver}.png"
        photo.write_bytes(winner.read_bytes())
        out = d / "Exports" / f"{kod}_{var}_v{ver}.png"
        compose(photo, out, v.get("headline", ""), v.get("body", ""), {**job.get("layout", {}), **v.get("layout", {})}, job.get("aspect", "4:5"), v.get("boxes"))
        for n in notes:
            add_note(kod, out.name, f"[domare] {n}", lab="static", av="QA")
        out_files.append(out)
        print(f"KLAR Exports/{out.name}")
    write_laget(kod, "static")
    return out_files


if __name__ == "__main__":
    a = sys.argv[1:]
    kod = a[0]
    if "--cost" in a:
        print(json.dumps(cost(kod, [x for x in a[1:] if not x.startswith("--")] or None), indent=1, ensure_ascii=False))
    else:
        b = int(a[a.index("--best") + 1]) if "--best" in a else None
        vs = [x for i, x in enumerate(a[1:]) if not x.startswith("--") and a[i] != "--best"]
        generate(kod, vs or None, b)
