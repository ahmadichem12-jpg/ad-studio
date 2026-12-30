"""Flera delar: byt flera scener i en hel video. Resten av bilden och hela originalljudet står kvar.

Flöde:
  1. new      videon hämtas och scenklippen hittas (ffmpeg). Varje scen får en bild.                       gratis
  2. valj     personen väljer scener. Varje vald scen blir en vanlig swap (studio/video/swap.py).           gratis
  3. tolka    planen skrivs för varje vald scen.                                                            under 1 credit per scen
  4. kor      de scener som saknar resultat körs en i taget. Klara scener körs aldrig om av sig själva.     kostar, kräver ja
  5. satt     de nya scenerna läggs på exakt sina bildrutor i originalet. Ljudet kopieras orört.            gratis

Allt räknas i bildrutor, så att längd, bildfrekvens och ljud blir desamma som i originalet.
Filer: edits/<KOD>/flera/<id>/: flera.json (sanningen), source.mp4, scen_<bildruta>.jpg, result.mp4.
CLI: python -m studio.video.multi <KOD> <id> tolka | kor | satt
"""
from __future__ import annotations
import json, math, re, shutil, sys, uuid
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from ..workspace import approve, batch_dir, link, list_batches, next_version, tag_of, write_laget
from .. import gen
from .probe import probe, frame_at, run as sh
from . import swap as SW

MAX_S = 15.0        # Seedance tar högst 15 s per klipp
MIN_SCEN_S = 0.4    # kortare "scener" är oftast blixtar eller falska klipp och slås ihop
GRANS = 10          # känslighet för scenklipp (ffmpeg scdet på färgbilden, 0–100)


def _dir(kod: str, mid: str) -> Path:
    if not re.fullmatch(r"[a-z0-9]{4,12}", mid):
        raise ValueError("ogiltigt id")
    d = batch_dir(kod, "video") / "flera" / mid
    if not d.exists():
        raise FileNotFoundError(f"{mid} finns inte i {kod}")
    return d


def _read(kod: str, mid: str) -> dict:
    return json.loads((_dir(kod, mid) / "flera.json").read_text(encoding="utf-8"))


def save(m: dict) -> dict:
    m["andrad"] = datetime.now().isoformat(timespec="seconds")
    (_dir(m["kod"], m["id"]) / "flera.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    return m


# ---------------------------------------------------------------- scener
def _rate(src: Path) -> Fraction:
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate,avg_frame_rate", "-of", "json", str(src)])
    st = json.loads(r.stdout)["streams"][0]

    def fr(x):
        n, d = x.split("/")
        return Fraction(int(n), int(d)) if int(d) else Fraction(0)
    a, b = fr(st["r_frame_rate"]), fr(st["avg_frame_rate"])
    if 0 < a <= 60:
        return a
    return b if 0 < b <= 60 else Fraction(30)


def _fps(m_or_rate) -> str:
    r = m_or_rate["fps"] if isinstance(m_or_rate, dict) else f"{m_or_rate.numerator}/{m_or_rate.denominator}"
    return f"fps={r}:start_time=0"  # bildruta n ligger alltid på tiden n/fps


def hitta_klipp(src: Path, rate: Fraction) -> tuple[list[int], int]:
    """(bildrutor där en ny scen börjar, antal bildrutor)."""
    r = sh(["ffmpeg", "-hide_banner", "-i", str(src), "-an", "-vf", f"{_fps(rate)},scale=320:-2,format=rgb24,scdet=threshold={GRANS}", "-f", "null", "-"])
    tot = int(re.findall(r"frame=\s*(\d+)", r.stderr)[-1])
    cuts = {round(float(t) * rate) for t in re.findall(r"lavfi\.scd\.time:\s*([\d.]+)", r.stderr)}
    minst = max(1, round(MIN_SCEN_S * rate))
    ut: list[int] = []
    for c in sorted(cuts):
        if c - (ut[-1] if ut else 0) >= minst and tot - c >= minst:
            ut.append(c)
    return ut, tot


def _scener(m: dict, cuts: list[int]) -> list[dict]:
    """Bygg scenlistan av klippunkterna. Scener med oförändrade gränser behåller sin swap."""
    rate, d = Fraction(m["fps"]), _dir(m["kod"], m["id"])
    gamla = {(s["fran"], s["till"]): s for s in m.get("scener", [])}
    g = [0, *cuts, m["rutor"]]
    ut = []
    for a, b in zip(g, g[1:]):
        s = gamla.get((a, b))
        if not s:
            bild = f"scen_{a}.jpg"
            if not (d / bild).exists():
                frame_at(d / "source.mp4", float((a + Fraction(1, 2)) / rate), d / bild, width=360)
            s = {"fran": a, "till": b, "bild": bild, "swap": "", "onskan": ""}
        langd = float((b - a) / rate)
        ut.append({**s, "start": round(float(a / rate), 2), "slut": round(float(b / rate), 2), "langd": round(langd, 2),
                   "for_lang": langd > MAX_S + 1e-6})
    return ut


def new(kod: str, kalla: str, onskan: str = "", val: dict | None = None, modell: str = "bytedance/seedance-2-mini",
        upplosning: str = "720p", namn: str = "") -> dict:
    mid = uuid.uuid4().hex[:8]
    d = batch_dir(kod, "video") / "flera" / mid
    d.mkdir(parents=True)
    try:
        typ = SW.hamta_kalla(kalla, d / "source.mp4")
        info = probe(d / "source.mp4")
        if not info["bredd"]:
            raise ValueError("filen har ingen bild")
        rate = _rate(d / "source.mp4")
        cuts, tot = hitta_klipp(d / "source.mp4", rate)
        m = {"id": mid, "kod": kod, "tagg": tag_of(kod), "namn": (namn or onskan or "Hel video")[:60], "status": "ny",
             "skapad": datetime.now().isoformat(timespec="seconds"), "kalla": {"typ": typ, "lank": kalla if typ != "fil" else Path(kalla).name},
             "fps": f"{rate.numerator}/{rate.denominator}", "rutor": tot, "langd": round(float(tot / rate), 2), "bredd": info["bredd"], "hojd": info["hojd"],
             "ljud": info["ljud"], "onskan": onskan, "val": {"karaktar": "", "rum": "", "produkter": [], **(val or {})},
             "modell": modell, "upplosning": upplosning, "scener": []}
        m["scener"] = _scener(m, cuts)
        save(m)
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    write_laget(kod, "video")
    return load(kod, mid)


def dela(kod: str, mid: str, vid: float) -> dict:
    """Dela scenen som ligger på tiden `vid` (sekunder)."""
    m = _read(kod, mid)
    c = round(Fraction(str(vid)) * Fraction(m["fps"]))
    cuts = sorted({s["fran"] for s in m["scener"][1:]} | {c})
    if not 0 < c < m["rutor"]:
        raise ValueError("tiden ligger utanför videon")
    return _byt_klipp(m, cuts)


def sla_ihop(kod: str, mid: str, nr: int) -> dict:
    """Slå ihop scen nr (0 = första) med nästa."""
    m = _read(kod, mid)
    if not 0 <= nr < len(m["scener"]) - 1:
        raise ValueError("det finns ingen nästa scen att slå ihop med")
    return _byt_klipp(m, [s["fran"] for i, s in enumerate(m["scener"]) if i not in (0, nr + 1)])


def _byt_klipp(m: dict, cuts: list[int]) -> dict:
    nya = _scener(m, cuts)
    kvar = {s["swap"] for s in nya if s["swap"]}
    bort = [s["swap"] for s in m["scener"] if s["swap"] and s["swap"] not in kvar]
    for sid in bort:
        if (SW._dir(m["kod"], sid) / "result.mp4").exists():
            raise ValueError("scenen är redan swappad, så den kan inte delas eller slås ihop")
    m["scener"] = nya
    save(m)
    for sid in bort:
        SW.delete(m["kod"], sid)
    return load(m["kod"], m["id"])


# ---------------------------------------------------------------- välj scener → swappar
def _sek(m: dict, sc: dict) -> int:
    v = gen.VIDEO_MODELS.get(m["modell"], gen.VIDEO_MODELS["bytedance/seedance-2-mini"])
    return int(max(v["min_s"], math.ceil(float((sc["till"] - sc["fran"]) / Fraction(m["fps"])) - 1e-6)))


def pris(m: dict, sc: dict) -> dict:
    return SW.estimate(m["modell"], _sek(m, sc), m["upplosning"], _sek(m, sc))


def _skapa_swap(m: dict, i: int) -> str:
    """Scenen som en vanlig swap. Referensklippet är exakt scenens bildrutor; är den kortare än det modellen gör
    fryses sista rutan, så att rörelsen ligger på samma tid i det nya klippet."""
    sc, kod = m["scener"][i], m["kod"]
    rate, sek = Fraction(m["fps"]), _sek(m, sc)
    sid = uuid.uuid4().hex[:8]
    d = SW._dir(kod, sid, True)
    src = _dir(kod, m["id"]) / "source.mp4"
    vf = (f"{_fps(m)},trim=start_frame={sc['fran']}:end_frame={sc['till']},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={sek},"
          "scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)',pad=ceil(iw/2)*2:ceil(ih/2)*2,setsar=1"
          + (",fps=24" if rate < 24 else ""))
    cmd = ["ffmpeg", "-hide_banner", "-y", "-i", str(src), "-vf", vf]
    if m["ljud"]:
        cmd += ["-af", f"atrim=start={float(sc['fran'] / rate):.5f}:end={float(sc['till'] / rate):.5f},asetpts=PTS-STARTPTS,apad", "-c:a", "aac", "-b:a", "128k"]
    sh([*cmd, "-t", str(sek), "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(d / "clip.mp4")])
    SW.frame_at(d / "clip.mp4", 0, d / "frame.jpg", width=1080)
    ci = probe(d / "clip.mp4")
    s = {"id": sid, "kod": kod, "tagg": m["tagg"], "namn": f"{m['namn'][:45]} · scen {i + 1}", "skapad": datetime.now().isoformat(timespec="seconds"), "status": "ny",
         "kalla": {"typ": "flera", "lank": m["kalla"]["lank"], "start": sc["start"], "slut": sc["slut"], "bredd": ci["bredd"], "hojd": ci["hojd"], "langd": round(ci["langd"], 2)},
         "onskan": sc["onskan"] or m["onskan"], "val": m["val"], "modell": m["modell"], "upplosning": m["upplosning"], "sekunder": sek,
         "aspect": SW.nearest_aspect(ci["bredd"], ci["hojd"]), "plan": {}, "analys": {}, "steg": {}, "qa": None,
         "flera": {"id": m["id"], "scen": i, "sekunder": sek}, "kostnad": {"uppskattad": 0, "verklig": 0.0}}
    s["kostnad"]["uppskattad"] = SW.estimate_for(s)["credits"]
    SW.save(s)
    return sid


def valj(kod: str, mid: str, scener: list[int], onskan: str | None = None, val: dict | None = None, modell: str | None = None,
         onskan_per_scen: dict | None = None) -> dict:
    """Välj vilka scener som ska bytas (0 = första). Scener som redan har ett resultat behålls även om de väljs bort eller önskan ändras."""
    m = _read(kod, mid)
    scener = sorted({int(i) for i in scener})
    if not scener:
        raise ValueError("välj minst en scen")
    if any(not 0 <= i < len(m["scener"]) for i in scener):
        raise ValueError("scenen finns inte")
    lang = [i + 1 for i in scener if m["scener"][i]["for_lang"]]
    if lang:
        raise ValueError(f"scen {', '.join(map(str, lang))} är längre än {MAX_S:g} s: dela den först")
    if onskan is not None:
        m["onskan"] = onskan
    if val is not None:
        m["val"] = {"karaktar": "", "rum": "", "produkter": [], **val}
    if modell:
        if modell not in gen.VIDEO_MODELS:
            raise ValueError("okänd modell")
        m["modell"] = modell
    per = {int(k): v for k, v in (onskan_per_scen or {}).items()}
    for i, sc in enumerate(m["scener"]):
        if i in per:
            sc["onskan"] = per[i]
        klar = sc["swap"] and (SW._dir(kod, sc["swap"]) / "result.mp4").exists()
        if klar:
            continue
        if sc["swap"]:
            s = SW.load(kod, sc["swap"])
            samma = (s["onskan"], s["val"], s["modell"]) == (sc["onskan"] or m["onskan"], m["val"], m["modell"])
            if i in scener and samma:
                continue
            SW.delete(kod, sc["swap"])
            sc["swap"] = ""
        if i in scener:
            sc["swap"] = _skapa_swap(m, i)
            save(m)
    m["status"] = "vald"
    save(m)
    return load(kod, mid)


# ---------------------------------------------------------------- läget
def load(kod: str, mid: str) -> dict:
    """flera.json + varje scens swap (status, plan, pris) och vad som återstår att betala."""
    m = _read(kod, mid)
    d = _dir(kod, mid)
    kvar, verklig = 0.0, 0.0
    for i, sc in enumerate(m["scener"]):
        sc["nr"] = i + 1
        sc["pris"] = None if sc["for_lang"] else pris(m, sc)["credits"]
        if not sc["swap"]:
            continue
        try:
            s = SW.load(kod, sc["swap"])
        except FileNotFoundError:   # swappen togs bort för hand: scenen är original igen
            sc["swap"] = ""
            continue
        sc["klar"] = (SW._dir(kod, sc["swap"]) / "result.mp4").exists()
        sc["swapinfo"] = {k: s.get(k) for k in ("status", "plan", "qa", "onskan", "fel", "kostnad", "modell")}
        sc["swapinfo"]["plan_ok"] = bool(s.get("plan")) and s.get("plan_v") == SW.PLAN_V
        verklig += s["kostnad"]["verklig"]
        if not sc["klar"]:
            kvar += s["kostnad"]["uppskattad"]
    m["har_resultat"] = (d / "result.mp4").exists()
    m["kostnad"] = {"kvar": round(kvar, 1), "kvar_usd": round(kvar * gen.USD_PER_CREDIT, 2), "verklig": round(verklig, 1)}
    m["lank"] = link(kod, "video") + f"/flera/{mid}"
    return m


def lista(tagg: str = "", kod: str = "") -> list[dict]:
    ut = []
    for b in list_batches("video", max_antal=1000):
        if (tagg and b["tagg"] != tagg) or (kod and b["kod"] != kod):
            continue
        for f in (batch_dir(b["kod"], "video") / "flera").glob("*/flera.json"):
            try:
                m = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            ut.append({k: m.get(k) for k in ("id", "kod", "tagg", "namn", "status", "skapad", "andrad", "langd", "fel")}
                      | {"har_resultat": (f.parent / "result.mp4").exists(), "bild": m["scener"][0]["bild"], "antal_scener": len(m["scener"]),
                         "antal_valda": sum(bool(s["swap"]) for s in m["scener"]), "lank": b["lank"] + f"/flera/{m['id']}"})
    ut.sort(key=lambda x: x.get("andrad") or "", reverse=True)
    return ut


# ---------------------------------------------------------------- tolka, kör, sätt ihop
def _valda(kod: str, mid: str) -> list[dict]:
    v = [s for s in load(kod, mid)["scener"] if s["swap"]]
    if not v:
        raise ValueError("inga scener är valda")
    return v


def _status(kod: str, mid: str, status: str, fel: str = "") -> None:
    m = _read(kod, mid)
    m["status"], m["fel"] = status, fel
    save(m)


def tolka(kod: str, mid: str, log=print) -> None:
    fel = []
    for sc in _valda(kod, mid):
        if sc["klar"] or sc["swapinfo"]["plan_ok"]:
            continue
        try:
            SW.tolka(kod, sc["swap"], log)
        except Exception as e:  # noqa: BLE001
            fel.append(f"scen {sc['nr']}: {str(e)[:200]}")
            log(f"FEL scen {sc['nr']}: {e}")
    _status(kod, mid, "fel" if fel else "tolkad", "; ".join(fel))
    if fel:
        raise RuntimeError("; ".join(fel))


def kor(kod: str, mid: str, log=print) -> None:
    valda = _valda(kod, mid)
    _status(kod, mid, "kors")
    fel = []
    for sc in valda:
        if sc["klar"]:
            log(f"scen {sc['nr']}: redan klar, körs inte om")
            continue
        try:
            log(f"######## scen {sc['nr']}")
            SW.kor(kod, sc["swap"], log)
        except Exception as e:  # noqa: BLE001
            fel.append(f"scen {sc['nr']}: {str(e)[:200]}")
    if len(fel) < len(valda):
        satt(kod, mid, log)
    if fel:
        _status(kod, mid, "fel", "; ".join(fel) + ". De scenerna är original i videon.")
        raise RuntimeError("; ".join(fel))


def starta(kod: str, mid: str, steg: str) -> dict:
    """Kör ett steg som bakgrundsjobb. Anroparen ansvarar för att kostnaden är godkänd (steg 'kor')."""
    from .. import jobs
    m = load(kod, mid)
    _valda(kod, mid)
    kostnad = {"tolka": "under 1 credit per scen", "kor": f"ca {m['kostnad']['kvar']:g} credits"}.get(steg, "gratis")
    return jobs.start_module(f"hel video {mid}: {steg}", "studio.video.multi", [kod, mid, steg], kod=kod, lab="video", kostnad=kostnad, steg=f"flera_{steg}")


def satt(kod: str, mid: str, log=print) -> dict:
    """Lägg de färdiga scenerna ovanpå originalet, på exakt sina bildrutor. Originalets ljud kopieras som det är."""
    m, d = _read(kod, mid), _dir(kod, mid)
    klara = [s for s in load(kod, mid)["scener"] if s["swap"] and s["klar"]]
    if not klara:
        raise ValueError("ingen scen är färdig än")
    w, h = m["bredd"] // 2 * 2, m["hojd"] // 2 * 2
    cmd = ["ffmpeg", "-hide_banner", "-y", "-i", str(d / "source.mp4")]
    fc = [f"[0:v]{_fps(m)},scale={w}:{h},setsar=1,format=yuv420p[b0]"]
    for k, s in enumerate(klara, 1):
        n = s["till"] - s["fran"]
        cmd += ["-i", str(SW._dir(kod, s["swap"]) / "result.mp4")]
        fc.append(f"[{k}:v]{_fps(m)},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=yuv420p,"
                  f"tpad=stop_mode=clone:stop={n},trim=end_frame={n},setpts=N+{s['fran']}[s{k}]")
        fc.append(f"[b{k - 1}][s{k}]overlay=eof_action=pass:enable='between(n,{s['fran']},{s['till'] - 1})'[b{k}]")
    ut = d / "result.tmp.mp4"
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[b{len(klara)}]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p"]
    svans = ["-movflags", "+faststart", str(ut)]
    log(f"== sätter ihop {len(klara)} nya scener med originalet")
    r = sh([*cmd, "-c:a", "copy", *svans], check=False)
    if r.returncode:   # ljudformatet går inte i mp4: koda om det
        r = sh([*cmd, "-c:a", "aac", "-b:a", "256k", *svans], check=False)
    if r.returncode:
        raise RuntimeError("kunde inte sätta ihop videon: " + r.stderr[-400:])
    ut.replace(d / "result.mp4")
    _status(kod, mid, "att_granska")
    write_laget(kod, "video")
    log("KLAR hel video")
    return load(kod, mid)


def set_status(kod: str, mid: str, status: str, av: str = "") -> dict:
    """Godkänd video sparas som export, så att den syns i Library och kan publiceras."""
    if status not in ("att_granska", "godkand", "avbojd"):
        raise ValueError("okänd status")
    m, d = _read(kod, mid), _dir(kod, mid)
    if not (d / "result.mp4").exists():
        raise ValueError("videon är inte ihopsatt än")
    if status == "godkand" and m["status"] != "godkand":
        fil = f"{kod}_Swap_v{next_version(kod, 'Swap')}.mp4"
        shutil.copy2(d / "result.mp4", batch_dir(kod, "video") / "Exports" / fil)
        approve(kod, fil, True, "video", av)
        m["export"] = fil
    m["status"], m["granskad_av"], m["fel"] = status, av, ""
    save(m)
    return load(kod, mid)


def delete(kod: str, mid: str) -> dict:
    m = _read(kod, mid)
    for sc in m["scener"]:
        if sc["swap"]:
            try:
                SW.delete(kod, sc["swap"])
            except FileNotFoundError:
                pass
    shutil.rmtree(_dir(kod, mid))
    return {"ok": True}


if __name__ == "__main__":
    a = sys.argv[1:]
    steg = {"tolka": tolka, "kor": kor, "satt": satt}
    if len(a) < 3 or a[2] not in steg:
        print(__doc__)
        sys.exit(1)
    steg[a[2]](a[0], a[1])
