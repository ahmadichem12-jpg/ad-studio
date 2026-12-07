"""ffprobe, kontaktark, zoom-bilder, tystnad. Allt gratis och lokalt."""
from __future__ import annotations
import json, re, subprocess
from pathlib import Path


def run(cmd: list[str], check=True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def probe(path: str | Path) -> dict:
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    j = json.loads(r.stdout)
    v = next((s for s in j.get("streams", []) if s["codec_type"] == "video"), None)
    a = next((s for s in j.get("streams", []) if s["codec_type"] == "audio"), None)
    fps = 0.0
    if v and v.get("r_frame_rate"):
        n, d = v["r_frame_rate"].split("/")
        fps = float(n) / float(d) if float(d) else 0
    rot = 0
    if v:
        for sd in v.get("side_data_list", []):
            if "rotation" in sd:
                rot = int(sd["rotation"])
        rot = int(v.get("tags", {}).get("rotate", rot) or 0)
    w, h = (v.get("width", 0), v.get("height", 0)) if v else (0, 0)
    if rot in (90, -90, 270):
        w, h = h, w
    return {"fil": Path(path).name, "langd": float(j.get("format", {}).get("duration", 0) or 0),
            "bredd": w, "hojd": h, "fps": round(fps, 2), "ljud": bool(a), "rotation": rot,
            "ljud_kanaler": a.get("channels") if a else 0}


def duration(path) -> float:
    return probe(path)["langd"]


def silences(path: str | Path, noise_db: float = -35, min_dur: float = 0.25) -> list[tuple[float, float]]:
    """Tysta avsnitt (start, slut) i en ljudfil."""
    r = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=n={noise_db}dB:d={min_dur}", "-f", "null", "-"], check=False)
    out, starts, res = r.stderr, [], []
    for m in re.finditer(r"silence_(start|end): ([\d.]+)", out):
        if m.group(1) == "start":
            starts.append(float(m.group(2)))
        elif starts:
            res.append((starts.pop(0), float(m.group(2))))
    for s in starts:
        res.append((s, duration(path)))
    return res


def speech_bounds(path, noise_db=-35) -> tuple[float, float]:
    """Första och sista icke-tysta ögonblicket (för att trimma luft i en röstfil)."""
    d = duration(path)
    sil = silences(path, noise_db, 0.15)
    start, end = 0.0, d
    for s, e in sil:
        if s <= 0.02:
            start = e
        if e >= d - 0.12:
            end = s
    return max(0.0, start), max(start + 0.1, end)


def loudness(path) -> dict:
    r = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], check=False)
    i = re.search(r"Integrated loudness:\s*I:\s+(-?[\d.]+) LUFS", r.stderr)
    lra = re.search(r"Loudness range:\s*LRA:\s+([\d.]+) LU", r.stderr)
    pk = re.search(r"True peak:\s*Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    return {"lufs": float(i.group(1)), "lra": float(lra.group(1)) if lra else 0.0, "peak": float(pk.group(1)) if pk else 0.0} if i else {}


def contact_sheet(video, out_jpg, fps: float = 1.0, cols: int = 6, width: int = 240, start: float = 0, end: float | None = None) -> Path:
    """Kontaktark: en bild per 1/fps sekund, i rutnät. Läs den med Read-verktyget."""
    d = end if end is not None else duration(video)
    n = max(1, int((d - start) * fps + 0.999))
    rows = max(1, (n + cols - 1) // cols)
    cmd = ["ffmpeg", "-hide_banner", "-y", "-ss", str(start), "-i", str(video), "-t", str(d - start),
           "-vf", f"fps={fps},scale={width}:-2,drawtext=text='%{{pts\\:hms}}':x=4:y=4:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.5,tile={cols}x{rows}",
           "-frames:v", "1", "-q:v", "4", str(out_jpg)]
    run(cmd)
    return Path(out_jpg)


def frame_at(video, t: float, out_jpg, width: int = 540) -> Path:
    run(["ffmpeg", "-hide_banner", "-y", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(out_jpg)])
    return Path(out_jpg)


def extract_audio(video, out_wav, start: float | None = None, end: float | None = None) -> Path:
    cmd = ["ffmpeg", "-hide_banner", "-y"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(video)]
    if end is not None and start is not None:
        cmd += ["-t", str(end - start)]
    cmd += ["-vn", "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(out_wav)]
    run(cmd)
    return Path(out_wav)
