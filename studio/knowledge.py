"""Kunskap: regler, skills, produktprofiler, research, guldmanus, sök. Allt är markdown i arbetsytan."""
from __future__ import annotations
import json, re
from pathlib import Path
from .config import HOME

RULE_FILES = {"annonsregler": "annonsregler.md", "ljud": "ljud.md", "ai": "ai.md", "oversattning": "oversattning.md",
              "copywriting": "copywriting.md", "statics": "statics.md", "sprakgranskning": "sprakgranskning.md", "beslut": "beslut.md"}


def rules(vilken: str = "annonsregler") -> str:
    p = HOME / "regler" / RULE_FILES.get(vilken, f"{vilken}.md")
    if not p.exists():
        return f"(regler/{p.name} finns inte ännu. Finns: {', '.join(x.stem for x in (HOME / 'regler').glob('*.md'))})"
    return p.read_text()


def write_rule(vilken: str, text: str) -> str:
    p = HOME / "regler" / RULE_FILES.get(vilken, f"{vilken}.md")
    p.write_text(text)
    return p.name


def append_rule(vilken: str, rad: str, kalla: str = "") -> str:
    p = HOME / "regler" / RULE_FILES.get(vilken, f"{vilken}.md")
    from datetime import date
    with p.open("a") as f:
        f.write(f"\n- {rad} ({date.today()}{', ' + kalla if kalla else ''})\n")
    return p.name


def list_skills() -> list[dict]:
    out = []
    for d in sorted((HOME / "skills").iterdir()):
        sk = d / "SKILL.md"
        if d.is_dir() and sk.exists():
            txt = sk.read_text()
            m = re.search(r"^description:\s*(.+)$", txt, re.M)
            out.append({"namn": d.name, "beskrivning": (m.group(1).strip().strip('"') if m else txt[:200]),
                        "referenser": sorted(p.name for p in (d / "references").glob("*")) if (d / "references").exists() else []})
    return out


def read_skill(namn: str, fil: str = "SKILL.md") -> str:
    p = (HOME / "skills" / namn / fil).resolve()
    if (HOME / "skills").resolve() not in p.parents or not p.exists():
        return f"(skill {namn}/{fil} finns inte. Finns: {', '.join(s['namn'] for s in list_skills())})"
    return p.read_text()


def list_products() -> list[dict]:
    out = []
    for p in sorted((HOME / "produkter").glob("*.md")):
        if p.name.startswith("_"):
            continue
        txt = p.read_text()
        m = re.search(r"^#\s*(.+)$", txt, re.M)
        out.append({"tagg": p.stem.split("-")[0], "fil": p.stem, "titel": m.group(1) if m else p.stem})
    return out


def read_product(tagg: str) -> str:
    cands = list((HOME / "produkter").glob(f"{tagg}.md")) + list((HOME / "produkter").glob(f"{tagg}-*.md"))
    if not cands:
        mall = HOME / "produkter" / "_mall.md"
        return f"(ingen produktprofil för {tagg}. Skapa produkter/{tagg}-<brand>.md från mallen:)\n\n" + (mall.read_text() if mall.exists() else "")
    return "\n\n".join(p.read_text() for p in cands)


def list_research(tagg: str) -> list[str]:
    d = HOME / "research" / tagg
    return sorted(str(p.relative_to(HOME / "research")) for p in d.rglob("*") if p.is_file()) if d.exists() else []


def read_research(tagg: str, fil: str) -> str:
    p = (HOME / "research" / fil).resolve() if "/" in fil else (HOME / "research" / tagg / fil).resolve()
    if (HOME / "research").resolve() not in p.parents or not p.exists():
        return f"(finns inte. Finns för {tagg}: {', '.join(list_research(tagg)) or 'inget'})"
    return p.read_text()


def gold(tagg: str = "", fil: str = "") -> str | list:
    d = HOME / "guldmanus"
    if fil:
        p = (d / fil).resolve()
        return p.read_text() if d.resolve() in p.parents and p.exists() else "(finns inte)"
    if tagg:
        return [str(p.relative_to(d)) for p in sorted(d.rglob("*.md")) if p.parts[-2] == tagg or p.name.startswith(tagg)]
    readme = d / "README.md"
    return readme.read_text() if readme.exists() else "Guldmanus: lägg dina bästa manus i guldmanus/<tagg>/<format>-<namn>.md. Regel: läs 2–3 i samma format innan du skriver ett nytt."


def search(ord: str, max_traffar: int = 12) -> list[dict]:
    """Sök i regler, skills, produkter, research, guldmanus: avsnitt (rubrik + stycke) som träffar."""
    hits = []
    pat = re.compile(re.escape(ord), re.I)
    for sub in ("regler", "skills", "produkter", "research", "guldmanus"):
        for p in (HOME / sub).rglob("*.md"):
            txt = p.read_text(errors="replace")
            heading = ""
            for block in re.split(r"\n(?=#)", txt):
                m = re.match(r"(#+\s*.+)", block)
                if m:
                    heading = m.group(1)
                if pat.search(block):
                    i = pat.search(block).start()
                    hits.append({"kalla": str(p.relative_to(HOME)), "avsnitt": heading.strip("# "),
                                 "text": block[max(0, i - 200): i + 400].strip()})
                    if len(hits) >= max_traffar:
                        return hits
    return hits


def map_of_knowledge(tagg: str = "") -> dict:
    out = {"husregler": rules("annonsregler"),
           "regler": [p.stem for p in (HOME / "regler").glob("*.md")],
           "skills": list_skills(), "produkter": list_products(),
           "guldmanus": gold(tagg) if tagg else gold()}
    if tagg:
        out["produktprofil"] = read_product(tagg)
        out["research"] = list_research(tagg)
    return out
