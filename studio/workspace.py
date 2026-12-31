"""Batcher, varianter, versioner, anteckningar, godkännanden och LÄGET.md.

En batch heter <TAGG>-batch<nr> (t.ex. P007-batch1) och ligger i edits/<KOD> (video) eller statics/<KOD> (static).
Video:   edit.json, brief.md, LÄGET.md, raw/ (råmaterial), raw/vo/ (röster), music/, Exports/<KOD>_<Variant>_v<N>.mp4
Static:  job.json, brief.md, copy.json, changes.json, reference.png, photos/, Exports/<KOD>_<Variant>_v<N>.png
Metadata som appen äger: .studio/notes.json, .studio/approvals.json, .studio/publish.json
"""
from __future__ import annotations
import json, re, shutil, time, uuid
from datetime import datetime
from pathlib import Path
from .config import HOME, load_settings

LABS = {"video": "edits", "static": "statics"}
EXPORT_RE = re.compile(r"^(?P<kod>.+?)_(?P<variant>[A-Za-z0-9]+)_v(?P<ver>\d+)\.(?P<ext>mp4|mov|png|jpg|jpeg|webp)$")


def lab_dir(lab: str) -> Path:
    if lab not in LABS:
        raise ValueError(f"okänt lab: {lab} (video eller static)")
    return HOME / LABS[lab]


def batch_dir(kod: str, lab: str = "video", create: bool = False) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_\-]*", kod or ""):
        raise ValueError(f"ogiltig batchkod: {kod!r}")
    d = lab_dir(lab) / kod
    if create:
        for sub in ["Exports", ".studio"] + (["raw", "raw/vo", "music"] if lab == "video" else ["photos"]):
            (d / sub).mkdir(parents=True, exist_ok=True)
    elif not d.exists():
        raise FileNotFoundError(f"batchen {kod} finns inte i {lab}")
    return d


def tag_of(kod: str) -> str:
    return kod.split("-batch")[0].split("-")[0]


def next_batch_kod(tagg: str) -> str:
    """Nästa lediga nummer för taggen, delat mellan video och static."""
    n = 0
    for lab in LABS:
        for d in lab_dir(lab).glob(f"{tagg}-batch*"):
            m = re.match(rf"{re.escape(tagg)}-batch(\d+)", d.name)
            if m:
                n = max(n, int(m.group(1)))
    return f"{tagg}-batch{n + 1}"


# ---------- metadata (anteckningar, godkännanden, publicering) ----------
def _meta(d: Path, name: str, default):
    p = d / ".studio" / f"{name}.json"
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError:
            pass
    return default


def _save_meta(d: Path, name: str, data) -> None:
    (d / ".studio").mkdir(exist_ok=True)
    (d / ".studio" / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))


def exports(kod: str, lab: str = "video") -> dict:
    """{variant: [{fil, version, storlek_kb, andrad}]} sorterat på version."""
    d = batch_dir(kod, lab)
    out: dict[str, list] = {}
    for f in sorted((d / "Exports").glob("*")):
        m = EXPORT_RE.match(f.name)
        if not m or m.group("kod") != kod:
            continue
        out.setdefault(m.group("variant"), []).append({
            "fil": f.name, "version": int(m.group("ver")), "storlek_kb": round(f.stat().st_size / 1024),
            "andrad": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes"),
        })
    for v in out.values():
        v.sort(key=lambda x: x["version"])
    return out


def next_version(kod: str, variant: str, lab: str = "video") -> int:
    return max([e["version"] for e in exports(kod, lab).get(variant, [])] + [0]) + 1


def files(kod: str, lab: str = "video", mapp: str = "") -> list[dict]:
    d = batch_dir(kod, lab)
    base = d / mapp if mapp else d
    out = []
    if not base.exists():
        return out
    for f in sorted(base.rglob("*") if not mapp else base.glob("*")):
        if f.is_file() and ".studio" not in f.parts and not f.name.startswith("."):
            out.append({"fil": str(f.relative_to(d)), "kb": round(f.stat().st_size / 1024, 1),
                        "andrad": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes")})
    return out


TEXT_EXT = {".json", ".md", ".txt", ".srt", ".yaml", ".yml", ".csv", ".html", ".url"}


def read_file(kod: str, fil: str, lab: str = "video") -> str:
    d = batch_dir(kod, lab)
    p = (d / fil).resolve()
    if d.resolve() not in p.parents or p.suffix.lower() not in TEXT_EXT:
        raise ValueError("bara textfiler i batchen (json, md, txt, srt, yaml, csv)")
    return p.read_text()


def write_file(kod: str, fil: str, innehall: str, lab: str = "video") -> dict:
    d = batch_dir(kod, lab, create=True)
    p = (d / fil).resolve()
    if d.resolve() not in p.parents or p.suffix.lower() not in TEXT_EXT:
        raise ValueError("bara textfiler i batchen (json, md, txt, srt, yaml, csv)")
    if p.parts and ".studio" in p.parts:
        raise ValueError("anteckningar, godkännanden och publicering ändras via sina egna verktyg")
    if p.suffix == ".json":
        json.loads(innehall)  # kontrolleras innan den sparas
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        shutil.copy2(p, p.with_name(p.name + ".prev"))
    p.write_text(innehall)
    write_laget(kod, lab)
    return {"ok": True, "fil": fil, "kb": round(len(innehall.encode()) / 1024, 1)}


# ---------- anteckningar ----------
def notes(kod: str, lab: str = "video") -> list[dict]:
    return _meta(batch_dir(kod, lab), "notes", [])


def add_note(kod: str, fil: str, text: str, lab: str = "video", sekund: float = 0, x=None, y=None, av: str = "") -> dict:
    d = batch_dir(kod, lab)
    ns = notes(kod, lab)
    n = {"id": uuid.uuid4().hex[:8], "fil": fil, "text": text, "status": "open", "sekund": sekund,
         "x": x, "y": y, "av": av, "tid": datetime.now().isoformat(timespec="minutes"), "svar": [],
         "rule": None}
    m = EXPORT_RE.match(fil)
    if m:
        n["variant"], n["version"] = m.group("variant"), int(m.group("ver"))
    ns.append(n)
    _save_meta(d, "notes", ns)
    write_laget(kod, lab)
    return n


def update_note(kod: str, anteckning_id: str, lab: str = "video", status: str = "", text: str = "",
                svar: str = "", av: str = "", rule: str | None = None) -> dict:
    d = batch_dir(kod, lab)
    ns = notes(kod, lab)
    for n in ns:
        if n["id"] == anteckning_id:
            if status in ("open", "done"):
                n["status"] = status
            if text:
                n["text"] = text
            if svar:
                n.setdefault("svar", []).append({"text": svar, "av": av, "tid": datetime.now().isoformat(timespec="minutes")})
            if rule is not None:
                n["rule"] = rule
            _save_meta(d, "notes", ns)
            write_laget(kod, lab)
            return n
    raise KeyError(f"anteckning {anteckning_id} finns inte")


# ---------- godkännanden ----------
def approvals(kod: str, lab: str = "video") -> dict:
    return _meta(batch_dir(kod, lab), "approvals", {})


def approve(kod: str, fil: str, godkand: bool = True, lab: str = "video", av: str = "") -> dict:
    d = batch_dir(kod, lab)
    a = approvals(kod, lab)
    m = EXPORT_RE.match(fil)
    if not m:
        raise ValueError("fil måste vara ett exportnamn, t.ex. P007-batch1_A_v2.mp4")
    if godkand:
        a[m.group("variant")] = {"fil": fil, "av": av, "tid": datetime.now().isoformat(timespec="minutes")}
    else:
        a.pop(m.group("variant"), None)
    _save_meta(d, "approvals", a)
    write_laget(kod, lab)
    return a


def all_approved(kod: str, lab: str = "video") -> bool:
    ex, a = exports(kod, lab), approvals(kod, lab)
    return bool(ex) and all(v in a for v in ex)


# ---------- publicering (kö) ----------
def publish_state(kod: str, lab: str = "video") -> dict | None:
    return _meta(batch_dir(kod, lab), "publish", None)


def set_publish_state(kod: str, lab: str, state: dict | None) -> None:
    _save_meta(batch_dir(kod, lab), "publish", state)
    write_laget(kod, lab)


# ---------- status och LÄGET ----------
def status_of(kod: str, lab: str = "video") -> str:
    ex = exports(kod, lab)
    if not ex:
        return "empty"
    pub = publish_state(kod, lab)
    if pub and pub.get("status") == "done":
        return "published"
    if pub and pub.get("status") == "queued":
        return "queued"
    if all_approved(kod, lab):
        return "approved"
    if any(n["status"] == "open" for n in notes(kod, lab)):
        return "notes"
    return "review"


def list_batches(lab: str = "video", sok: str = "", max_antal: int = 30) -> list[dict]:
    from .jobs import running_for
    out = []
    for d in lab_dir(lab).iterdir():
        if not d.is_dir() or d.name.startswith(".") or (sok and sok.lower() not in d.name.lower()):
            continue
        kod = d.name
        ex = exports(kod, lab)
        out.append({
            "kod": kod, "tagg": tag_of(kod), "lab": lab, "status": status_of(kod, lab),
            "varianter": {v: len(vs) for v, vs in ex.items()},
            "oppna_anteckningar": sum(1 for n in notes(kod, lab) if n["status"] == "open"),
            "senaste_version": {v: vs[-1]["fil"] for v, vs in ex.items()},
            "godkanda": list(approvals(kod, lab)),
            "jobb_kors": bool(running_for(kod)),
            "publicering": publish_state(kod, lab),
            "andrad": datetime.fromtimestamp(d.stat().st_mtime).isoformat(timespec="minutes"),
            "lank": link(kod, lab),
            "namn": (d / "namn.txt").read_text().strip() if (d / "namn.txt").exists() else "",
        })
    out.sort(key=lambda b: b["andrad"], reverse=True)
    return out[:max_antal]


def link(kod: str, lab: str = "video") -> str:
    return f"{load_settings()['bas_url'].rstrip('/')}/#lab/{lab}/{tag_of(kod)}/{kod}"


def tolka_batch(text: str) -> tuple[str, int | None]:
    """'P009', 'p009 batch 2', 'P009-batch2', 'P009 2' eller 'norwik 2' -> (tagg, nummer eller None)."""
    s = (text or "").strip()
    m = re.fullmatch(r"(.+?)[\s_-]*batch[\s_-]*(\d+)", s, re.I) or re.fullmatch(r"(.+?)[\s-]+(\d+)", s)
    namn, nr = (m[1].strip(), int(m[2])) if m else (s, None)
    from .knowledge import list_products
    traffar = [p["tagg"] for p in list_products() if "-" in p["fil"] and p["fil"].split("-", 1)[1].lower() == namn.lower()]
    if len(traffar) > 1:
        raise ValueError(f"{namn} har flera projekt ({', '.join(traffar)}). Skriv projektet, t.ex. {traffar[0]} batch 1")
    tagg = traffar[0] if traffar else namn.upper() if re.fullmatch(r"p\d+", namn, re.I) else namn
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", tagg) or nr == 0:
        raise ValueError(f"förstår inte {s!r}. Skriv t.ex. P009 eller P009 batch 2")
    return tagg, nr


def open_or_create(text: str, lab: str = "video", brief: str = "") -> dict:
    """Skapar batchen, eller öppnar den om numret redan finns (fanns=True, inget skrivs över). Utan nummer: nästa lediga."""
    tagg, nr = tolka_batch(text)
    kod = f"{tagg}-batch{nr}" if nr else next_batch_kod(tagg)
    if (lab_dir(lab) / kod).exists():
        return {"kod": kod, "tagg": tagg, "lab": lab, "lank": link(kod, lab), "fanns": True}
    for annan in LABS:
        if annan != lab and (lab_dir(annan) / kod).exists():
            raise ValueError(f"{kod} finns redan i {annan}. Välj ett annat nummer")
    return {**create_batch(kod, lab, brief), "tagg": tagg, "fanns": False}


def create_batch(kod: str, lab: str = "video", brief: str = "") -> dict:
    d = batch_dir(kod, lab, create=True)
    if brief and not (d / "brief.md").exists():
        (d / "brief.md").write_text(brief)
    if lab == "video" and not (d / "edit.json").exists():
        from .video.edit_schema import template_edit
        (d / "edit.json").write_text(json.dumps(template_edit(kod), indent=2, ensure_ascii=False))
    if lab == "static" and not (d / "job.json").exists():
        from .statics.job_schema import template_job
        (d / "job.json").write_text(json.dumps(template_job(kod), indent=2, ensure_ascii=False))
    write_laget(kod, lab)
    return {"kod": kod, "lab": lab, "lank": link(kod, lab)}


def delete_batch(kod: str, lab: str = "video") -> dict:
    """Flyttas till .trash så det går att ångra."""
    d = batch_dir(kod, lab)
    trash = HOME / ".trash" / lab
    trash.mkdir(parents=True, exist_ok=True)
    dst = trash / f"{kod}__{int(time.time())}"
    shutil.move(str(d), str(dst))
    return {"ok": True, "flyttad_till": str(dst)}


def write_laget(kod: str, lab: str = "video") -> str:
    """LÄGET.md: vad som är gjort och hur små ändringar görs. Skrivs om automatiskt."""
    d = batch_dir(kod, lab)
    ex, a, ns, pub = exports(kod, lab), approvals(kod, lab), notes(kod, lab), publish_state(kod, lab)
    L = [f"# LÄGET: {lab} / {kod}",
         f"Skrivs om automatiskt (senast {datetime.now():%Y-%m-%d %H:%M}). Läs den här filen FÖRST, sedan direkt på ändringen.",
         "", f"Appen: {link(kod, lab)}", f"Status: {status_of(kod, lab)}", "", "## Varianter"]
    for v, vs in ex.items():
        g = a.get(v)
        L.append(f"- **{v}**: {len(vs)} version(er), senaste `{vs[-1]['fil']}`" + (f", godkänd ({g['fil']})" if g else ", ej godkänd"))
    if not ex:
        L.append("- inga exporter ännu")
    L += ["", f"## Öppna anteckningar ({sum(1 for n in ns if n['status']=='open')})"]
    for n in ns:
        if n["status"] == "open":
            where = f"{n['sekund']:.1f}s" if lab == "video" else f"x={n.get('x')}, y={n.get('y')}"
            L.append(f"- [{n['id']}] {n['fil']} @ {where}: {n['text']}")
    L += ["", "## Publicering: " + (f"{pub['status']}" if pub else "ej köad"), ""]
    if lab == "video":
        L += ["## Hur man ändrar (välj snabbaste vägen)",
              "**Snabbväg, ingen ny röst behövs** (volym, flytta/ta bort replik, musik, caption, klipp): inga AI-anrop.",
              "1. Ändra `edit.json` (skriv_batchfil). Fält: se `studio/video/edit_schema.py` eller `produktion(kod, '')`.",
              "2. `produktion(kod, 'plan')` visar tidslinjen gratis. `produktion(kod, 'bygg', ['A'])` renderar en variant i taget.",
              "3. Varje bygge blir nästa version i Exports/ och får QA-noter automatiskt. Gamla exporter skrivs aldrig över.",
              "4. Kräver ändringen nya röstklipp (`produktion(kod, 'rost', ...)`) kostar det credits: fråga först.",
              "", "## Regler att läsa först", "`regler/annonsregler.md` alltid; `regler/ljud.md` om röst/ljud/musik; `regler/ai.md` om något genereras."]
    else:
        L += ["## Hur man ändrar", "1. Ändra `job.json` (prompt, text, layout) med skriv_batchfil.",
              "2. Bara text ändrad: `produktion(kod, 'static_komponera', ['V1'])` är gratis.",
              "3. Ny bild: `produktion(kod, 'static_kostnad')` först, sedan `static_generera` med godkann_kostnad=True efter ja.",
              "4. Förklara varje ny version i `changes.json` (`{\"V1\": {\"2\": \"vad och varför\"}}`)."]
    text = "\n".join(L) + "\n"
    (d / "LÄGET.md").write_text(text)
    return text


def batch_state(kod: str, lab: str = "video") -> dict:
    from .jobs import running_for, job_log
    d = batch_dir(kod, lab)
    laget = write_laget(kod, lab)
    run = running_for(kod)
    extra = {}
    for name in ("brief.md", "changes.json", "copy.json", "reference.json", "namn.txt"):
        if (d / name).exists():
            extra[name] = (d / name).read_text()[:20000]
    return {"kod": kod, "lab": lab, "tagg": tag_of(kod), "status": status_of(kod, lab), "lank": link(kod, lab),
            "varianter": exports(kod, lab), "filer": files(kod, lab), "anteckningar": notes(kod, lab),
            "godkanda": approvals(kod, lab), "jobb": {"running": bool(run), "jobb": run},
            "publicering": publish_state(kod, lab), "laget": laget, "extra": extra}
