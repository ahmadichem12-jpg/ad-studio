"""Rendera varianter från edit.json: plan (gratis, inget renderas) och bygg (ffmpeg).

python -m studio.video.build <KOD> plan
python -m studio.video.build <KOD> A|B|all
"""
from __future__ import annotations
import json, re, shutil, subprocess, sys, tempfile
from dataclasses import dataclass, field
from pathlib import Path
from ..config import HOME, load_settings
from ..workspace import batch_dir, next_version, write_laget
from ..providers.base import Word
from .probe import probe, duration, speech_bounds, extract_audio, silences, run
from .captions import render_text_png, group_words
from .edit_schema import validate
from .transcribe import get_words

CLIP_EXT = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".mp3", ".wav", ".m4a", ".aac", ".jpg", ".jpeg", ".png")


def norm(s: str) -> str:
    return re.sub(r"[^\wåäöæøüß]+", " ", s.lower()).strip()


@dataclass
class Shot:
    clip: Path
    name: str
    start: float          # i delen (relativt delens början)
    dur: float
    src_in: float
    speed: float = 1.0
    punch: float = 1.0
    grade: str = ""
    room_gain: float | None = None
    caption_y: float | None = None
    why: str = ""
    warn: list = field(default_factory=list)


@dataclass
class VoicePiece:
    src: Path
    src_in: float
    src_out: float
    vol: float = 1.0
    at: float = 0.0       # start i delen


class Builder:
    def __init__(self, kod: str, lab: str = "video"):
        self.kod = kod
        self.dir = batch_dir(kod, lab)
        self.edit = json.loads((self.dir / "edit.json").read_text())
        errs = validate(self.edit)
        if errs:
            raise ValueError("edit.json: " + "; ".join(errs))
        self.settings = load_settings()
        fmt = self.edit.get("format") or self.settings["format"]
        self.W, self.H, self.FPS = int(fmt["w"]), int(fmt["h"]), int(fmt["fps"])
        self.lang = self.edit.get("sprak", "")
        self.gaps = {"word": 0.08, "sentence": 0.16, "part": 0.10, **(self.edit.get("voice_gaps") or {})}
        self.cap = {**self.settings["captions"], **(self.edit.get("captions") or {})}
        self.work = self.dir / ".work"
        self.work.mkdir(exist_ok=True)
        self.warns: list[str] = []
        self.log: list[str] = []

    # ---------- hjälp ----------
    def say(self, s: str):
        self.log.append(s)
        print(s, flush=True)

    def warn(self, s: str):
        self.warns.append(s)
        self.say("WARN " + s)

    def resolve(self, name: str) -> Path:
        """Klippnamn (B001) eller relativ sökväg -> fil i raw/ (eller raw_from-batchens raw/)."""
        dirs = [self.dir]
        if self.edit.get("raw_from"):
            dirs.append(batch_dir(self.edit["raw_from"]))
        for d in dirs:
            p = d / name
            if p.exists():
                return p
            for sub in ("raw", "raw/vo", "raw/sfx", "music", ""):
                base = d / sub if sub else d
                for ext in CLIP_EXT:
                    q = base / f"{name}{ext}"
                    if q.exists():
                        return q
                for q in base.glob(f"{name}.*"):
                    if q.suffix.lower() in CLIP_EXT:
                        return q
        raise FileNotFoundError(f"klippet '{name}' finns inte i raw/ (eller raw_from)")

    # ---------- röst ----------
    def build_voice(self, part_name: str, part: dict) -> tuple[list[VoicePiece], list[Word], list[dict], float]:
        """Röstsegment -> bitar att klippa ihop, ord med tider (relativt delen), segmentspann, delens längd."""
        pieces: list[VoicePiece] = []
        words: list[Word] = []
        spans: list[dict] = []
        t = 0.0
        pauses = {norm(p["after"]): float(p["dur"]) for p in part.get("pauses", [])}
        for i, seg in enumerate(part.get("voice", [])):
            vol = float(seg.get("vol", 1.0))
            script = seg.get("script", "")
            if "file" in seg:
                src = self.resolve(seg["file"])
                a_in, a_out = (speech_bounds(src) if seg.get("trim", True) else (0.0, duration(src)))
                audio_for_words = src
                ws, source = get_words(src, script, self.lang)
                ws = [w for w in ws if w.end > a_in and w.start < a_out] or ws
            else:
                src = self.resolve(seg["clip"])
                a_in, a_out = float(seg["in"]), float(seg["out"])
                wav = self.work / f"{part_name}_v{i}_{seg['clip']}.wav"
                if not wav.exists():
                    extract_audio(src, wav, a_in, a_out)
                ws, source = get_words(wav, script, self.lang)
                ws = [Word(w.text, w.start + a_in, w.end + a_in, ) for w in ws]
            self.say(f"  röst {part_name}[{i}] {src.name} {a_in:.2f}-{a_out:.2f}s ({a_out-a_in:.2f}s, ordtider: {source})")
            # klipp bort inre tystnad > tröskel: bygg behåll-intervall mellan orden
            keep = [[a_in, a_out]]
            if ws and len(ws) > 1 and source != "uniform":
                keep = []
                cur = [a_in, ws[0].end]
                for prev, w in zip(ws, ws[1:]):
                    gap = w.start - prev.end
                    want = pauses.get(norm(prev.text), self.gaps["sentence"] if re.search(r"[.!?]$", prev.text) else self.gaps["word"])
                    if gap > want + 0.25:
                        cur[1] = prev.end + want / 2
                        keep.append(cur)
                        cur = [w.start - want / 2, w.end]
                    else:
                        cur[1] = w.end
                cur[1] = a_out
                keep.append(cur)
            seg_start = t
            new_words: list[Word] = []
            for k0, k1 in keep:
                k1 = max(k1, k0 + 0.05)
                pieces.append(VoicePiece(src if "file" in seg else wav, k0 - (0 if "file" in seg else a_in), k1 - (0 if "file" in seg else a_in), vol, t))
                for w in ws:
                    if k0 - 0.01 <= w.start < k1:
                        new_words.append(Word(w.text, t + (w.start - k0), t + (min(w.end, k1) - k0)))
                t += k1 - k0
                # paus som tillför något: efter sista ordet i intervallet
                last = [w for w in ws if k0 <= w.start < k1]
                if last and norm(last[-1].text) in pauses and (k0, k1) != tuple(keep[-1]):
                    pass  # pausen ligger redan i gapet ovan
            spans.append({"i": i, "clip": seg.get("clip"), "in": a_in, "out": a_out, "start": seg_start, "end": t, "script": script})
            words += new_words
            # paus efter segmentets sista ord
            if ws and norm(ws[-1].text) in pauses:
                t += pauses[norm(ws[-1].text)]
            elif i < len(part.get("voice", [])) - 1:
                t += self.gaps["sentence"]
        return pieces, words, spans, t

    # ---------- shots ----------
    def plan_part(self, part_name: str, part: dict, part_words: list[Word], spans: list[dict], part_len: float) -> list[Shot]:
        shots: list[Shot] = []
        t = 0.0
        text_only = not part.get("voice")
        for i, s in enumerate(part.get("shots", [])):
            src = self.resolve(s["clip"])
            clip_len = duration(src) if src.suffix.lower() not in (".jpg", ".jpeg", ".png") else 10_000
            speed = float(s.get("speed", 1.0))
            # längd
            if "dur" in s:
                dur = float(s["dur"])
            elif s.get("sync"):
                sp = next((x for x in spans if x.get("clip") == s["clip"] and abs(float(s.get("in", x["in"])) - x["in"]) < 0.3), None)
                if sp:
                    dur = sp["end"] - sp["start"]
                    s = {**s, "in": sp["in"]}
                    if t < sp["start"] - 0.05 and i > 0:
                        shots[-1].dur += sp["start"] - t
                        t = sp["start"]
                else:
                    dur = 2.0
                    self.warn(f"{part_name} shot {i}: sync men inget röstsegment med samma clip/in; 2 s")
            elif "until" in s:
                target = norm(s["until"])
                hit = None
                for w_i, w in enumerate(part_words):
                    if w.end <= t + 0.05:
                        continue
                    phrase = norm(" ".join(x.text for x in part_words[w_i:w_i + len(target.split())]))
                    if phrase == target:
                        hit = part_words[w_i + len(target.split()) - 1].end
                        break
                if hit is None:
                    self.warn(f"{part_name} shot {i}: hittar inte ordet '{s['until']}' efter {t:.2f}s; 2 s")
                    hit = t + 2.0
                dur = hit - t
            elif i == len(part["shots"]) - 1:
                dur = max(0.3, part_len - t) if not text_only else float(s.get("dur", 2.0))
            else:
                dur = 2.0
                self.warn(f"{part_name} shot {i}: saknar dur/until/sync; 2 s")
            # in-punkt
            src_in = s.get("in", 0)
            if isinstance(src_in, str) and src_in.startswith("moment:"):
                m = re.match(r"moment:([\d.]+)@(.+)", src_in)
                moment, word = float(m.group(1)), norm(m.group(2))
                wt = next((w.start for w in part_words if w.start >= t - 0.05 and norm(w.text) == word.split()[0]), None)
                if wt is None:
                    self.warn(f"{part_name} shot {i}: moment-ordet '{m.group(2)}' hittas inte; in={moment}")
                    src_in = moment
                else:
                    src_in = max(0.0, moment - (wt - t) * speed)
            src_in = float(src_in)
            need = dur * speed
            if src_in + need > clip_len + 0.05:
                self.warn(f"{part_name} shot {i} ({s['clip']}): klippet tar slut ({clip_len:.2f}s) men {need:.2f}s behövs från {src_in:.2f}s; sista bildrutan fryses")
            shots.append(Shot(src, s["clip"], t, dur, src_in, speed, float(s.get("punch", 1.0)), s.get("grade", ""),
                              s.get("room_gain"), s.get("caption_y", part.get("caption_y")), s.get("_why", "")))
            t += dur
        if not text_only and t > part_len + 0.05:
            self.warn(f"{part_name}: shots ({t:.2f}s) längre än rösten ({part_len:.2f}s); delen förlängs")
        return shots

    def plan(self, variant: str) -> dict:
        parts = self.edit["varianter"][variant]
        timeline, all_words, offset = [], [], 0.0
        for pn in parts:
            part = self.edit["delar"][pn]
            pieces, words, spans, plen = self.build_voice(pn, part)
            shots = self.plan_part(pn, part, words, spans, plen)
            plen_eff = max(plen, sum(s.dur for s in shots))
            timeline.append({"del": pn, "start": offset, "langd": plen_eff, "pieces": pieces, "words": words, "shots": shots,
                             "part": part, "spans": spans, "voice_len": plen})
            all_words += [Word(w.text, w.start + offset, w.end + offset) for w in words]
            offset += plen_eff + self.gaps["part"]
        total = offset - self.gaps["part"]
        if self.edit.get("max_len") and total > float(self.edit["max_len"]):
            self.warn(f"{variant}: {total:.1f}s över taket {self.edit['max_len']}s")
        return {"variant": variant, "langd": total, "delar": timeline, "words": all_words}

    def describe(self, p: dict) -> str:
        L = [f"== {self.kod} variant {p['variant']}: {p['langd']:.2f}s"]
        for d in p["delar"]:
            L.append(f"-- {d['del']} @ {d['start']:.2f}s, {d['langd']:.2f}s (röst {d['voice_len']:.2f}s)")
            for s in d["shots"]:
                L.append(f"   {d['start']+s.start:6.2f}-{d['start']+s.start+s.dur:6.2f}  {s.name} in={s.src_in:.2f}" +
                         (f" x{s.speed}" if s.speed != 1 else "") + (f"  ({s.why})" if s.why else ""))
            caps = group_words(d["words"], int(self.cap["max_chars"]))
            for g in caps:
                L.append(f"   cap {d['start']+g['start']:6.2f}-{d['start']+g['end']:6.2f}  {g['text']}")
        for w in self.warns:
            L.append("WARN " + w)
        return "\n".join(L)

    # ---------- rendering ----------
    def render_shot(self, s: Shot, idx: int, out: Path):
        vf = []
        is_img = s.clip.suffix.lower() in (".jpg", ".jpeg", ".png")
        W, H = self.W, self.H
        vf.append(f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}")
        if s.punch and s.punch != 1.0:
            cw, ch = int(W / s.punch), int(H / s.punch)
            vf.append(f"crop={cw}:{ch},scale={W}:{H}")
        if s.grade:
            vf.append(s.grade)
        if s.speed != 1.0:
            vf.append(f"setpts=PTS/{s.speed}")
        vf.append(f"fps={self.FPS},format=yuv420p")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        if is_img:
            cmd += ["-loop", "1", "-i", str(s.clip), "-t", f"{s.dur:.3f}"]
        else:
            cmd += ["-ss", f"{s.src_in:.3f}", "-i", str(s.clip), "-t", f"{s.dur * s.speed:.3f}"]
        cmd += ["-an", "-vf", ",".join(vf), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(out)]
        run(cmd)
        # kortare än tänkt (klippet tog slut): frys sista bildrutan
        got = duration(out)
        if got < s.dur - 0.05:
            pad = out.with_name(out.stem + "_pad.mp4")
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out), "-vf",
                 f"tpad=stop_mode=clone:stop_duration={s.dur - got:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(pad)])
            shutil.move(pad, out)
        # klippets eget ljud (rumsljud)
        wav = out.with_suffix(".wav")
        gain = s.room_gain if s.room_gain is not None else float(self.edit.get("clip_vol", 0.25))
        if not is_img and probe(s.clip)["ljud"] and gain > 0:
            r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{s.src_in:.3f}", "-i", str(s.clip),
                     "-t", f"{s.dur * s.speed:.3f}", "-vn", "-af", f"atempo={min(2.0, max(0.5, s.speed))},volume={gain},apad=whole_dur={s.dur:.3f}",
                     "-ac", "2", "-ar", "44100", "-t", f"{s.dur:.3f}", str(wav)], check=False)
            if r.returncode == 0:
                return wav
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{s.dur:.3f}", str(wav)])
        return wav

    def concat(self, files: list[Path], out: Path, audio=False):
        lst = out.with_suffix(".txt")
        lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files))
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)])

    def build_voice_wav(self, p: dict, out: Path):
        """Alla röstbitar på sina platser i tidslinjen, tystnad emellan, som en wav."""
        segs, cursor = [], 0.0
        for d in p["delar"]:
            for x in d["pieces"]:
                at = d["start"] + x.at
                if at > cursor + 0.005:
                    segs.append(("sil", at - cursor)); cursor = at
                segs.append(("piece", x)); cursor += x.src_out - x.src_in
            end = d["start"] + d["langd"]
            if end > cursor + 0.005:
                segs.append(("sil", end - cursor)); cursor = end
        parts = []
        for i, (kind, x) in enumerate(segs):
            f = self.work / f"_v_{i}.wav"
            if kind == "sil":
                run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{x:.3f}", str(f)])
            else:
                run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{x.src_in:.3f}", "-i", str(x.src), "-t", f"{x.src_out - x.src_in:.3f}",
                     "-af", f"volume={x.vol * float(self.edit.get('voice_vol', 1.0))}", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(f)])
            parts.append(f)
        self.concat(parts, out)

    def caption_track(self, p: dict, out_list: Path) -> int:
        """PNG per caption-grupp/rubrik + två concat-listor (captions.txt, texts.txt) med durations."""
        W, H = self.W, self.H
        items = []  # (start, end, png, lager)
        n = 0
        empty = self.work / "_empty.png"
        if not empty.exists():
            from PIL import Image
            Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(empty)
        for d in p["delar"]:
            part = d["part"]
            style = self.cap.get("style", "box")
            if part.get("captions", True) and style != "none":
                y = part.get("caption_y") or self.cap.get("y", 0.7)
                script = " ".join(v.get("script", "") for v in part.get("voice", []))
                full = part.get("caption_full") or script.strip().lower().startswith("pov")
                rep = self.cap.get("replace") or {}
                if full and script:
                    txt = script
                    for a, b in rep.items():
                        txt = txt.replace(a, b)
                    png = self.work / f"cap_{n}.png"; n += 1
                    render_text_png(txt, W, H, y, int(self.cap.get("size", 60)), style, self.cap.get("font", "Inter-Bold"),
                                    int(self.cap.get("max_chars", 22)), out=png)
                    items.append((d["start"], d["start"] + d["langd"], png, 0))
                else:
                    groups = group_words(d["words"], int(self.cap.get("max_chars", 22)))
                    for gi, g in enumerate(groups):
                        txt = g["text"]
                        for a, b in rep.items():
                            txt = txt.replace(a, b)
                        # per-shot caption_y: ta shoten där gruppen börjar
                        yy = y
                        for s in d["shots"]:
                            if s.start <= g["start"] < s.start + s.dur and s.caption_y:
                                yy = s.caption_y
                        png = self.work / f"cap_{n}.png"; n += 1
                        render_text_png(txt, W, H, yy, int(self.cap.get("size", 60)), style, self.cap.get("font", "Inter-Bold"),
                                        int(self.cap.get("max_chars", 22)), out=png)
                        end = groups[gi + 1]["start"] if gi + 1 < len(groups) else g["end"] + 0.25
                        items.append((d["start"] + g["start"], d["start"] + min(end, d["langd"]), png, 0))
            for tx in part.get("texts", []):
                png = self.work / f"txt_{n}.png"; n += 1
                render_text_png(tx["text"], W, H, float(tx.get("y", 0.2)), int(tx.get("size", 76)), tx.get("style", "box"),
                                self.cap.get("font", "Inter-Bold"), int(tx.get("max_chars", 18)), out=png, bold=tx.get("bold", True),
                                color=tx.get("color"), box_color=tx.get("box_color"))
                items.append((d["start"] + float(tx.get("from", 0)), d["start"] + float(tx.get("to", d["langd"])), png, 1))
        total = p["langd"]
        for layer, name in ((0, out_list), (1, out_list.with_name("texts.txt"))):
            lines, t = [], 0.0
            for st, en, png, lay in sorted(items, key=lambda x: x[0]):
                if lay != layer:
                    continue
                st, en = max(st, t), min(en, total)
                if en <= st:
                    continue
                if st > t:
                    lines.append(f"file '{empty.as_posix()}'\nduration {st - t:.3f}\n")
                lines.append(f"file '{png.as_posix()}'\nduration {en - st:.3f}\n")
                t = en
            if t < total:
                lines.append(f"file '{empty.as_posix()}'\nduration {total - t + 0.5:.3f}\n")
            lines.append(f"file '{empty.as_posix()}'\n")
            name.write_text("".join(lines))
        return len(items)

    def build(self, variant: str) -> Path:
        self.warns.clear()
        p = self.plan(variant)
        self.say(self.describe(p))
        wd = self.work / variant
        if wd.exists():
            shutil.rmtree(wd)
        wd.mkdir(parents=True)
        self.work = wd
        # 1. shots
        vids, rooms = [], []
        k = 0
        for d in p["delar"]:
            for s in d["shots"]:
                out = wd / f"shot_{k:03d}.mp4"
                self.say(f"  render {k} {s.name} {s.dur:.2f}s")
                rooms.append(self.render_shot(s, k, out))
                vids.append(out)
                k += 1
            # luft mellan delar: fryst sista bild
            if d is not p["delar"][-1] and self.gaps["part"] > 0:
                gap = wd / f"gap_{k:03d}.mp4"
                run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-sseof", "-0.1", "-i", str(vids[-1]), "-frames:v", "1",
                     "-vf", f"tpad=stop_mode=clone:stop_duration={self.gaps['part']:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(gap)])
                run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{self.gaps['part']:.3f}", str(gap.with_suffix('.wav'))])
                vids.append(gap); rooms.append(gap.with_suffix(".wav"))
        video = wd / "video.mp4"
        self.concat(vids, video)
        room = wd / "room.wav"
        self.concat(rooms, room)
        # 2. röst
        voice = wd / "voice.wav"
        self.build_voice_wav(p, voice)
        # 3. captions/texter
        caps = wd / "captions.txt"
        ncap = self.caption_track(p, caps)
        # 4. mix: voice + room (+ room_tone loop) (+ music ducked) (+ sfx)
        total = p["langd"]
        inputs = ["-i", str(video), "-f", "concat", "-safe", "0", "-i", str(caps), "-f", "concat", "-safe", "0", "-i", str(caps.with_name("texts.txt")),
                  "-i", str(voice), "-i", str(room)]
        fc = ["[0:v][1:v]overlay=0:0:format=auto:eof_action=pass[v1]", "[v1][2:v]overlay=0:0:format=auto:eof_action=pass[v]"]
        amix = ["[3:a]", "[4:a]"]
        n_in = 5
        rt = self.edit.get("room_tone")
        if rt and rt.get("clip"):
            src = self.resolve(rt["clip"])
            inputs += ["-stream_loop", "-1", "-ss", str(rt.get("in", 0)), "-i", str(src)]
            fc.append(f"[{n_in}:a]volume={float(rt.get('gain', 0.5))},atrim=0:{total:.3f},asetpts=PTS-STARTPTS[rt]")
            amix.append("[rt]"); n_in += 1
        mu = self.edit.get("music")
        if mu and mu.get("file"):
            src = self.resolve(mu["file"])
            inputs += ["-stream_loop", "-1", "-ss", str(mu.get("in", 0)), "-i", str(src)]
            g = float(mu.get("gain_db", -18)); duck = abs(float(mu.get("duck_db", -10)))
            ratio = min(20, max(1.5, duck / 2))
            fc.append(f"[{n_in}:a]volume={g}dB,atrim=0:{total:.3f},asetpts=PTS-STARTPTS[mraw]")
            fc.append("[3:a]asplit[vmix][vkey]")
            fc.append(f"[mraw][vkey]sidechaincompress=threshold=0.02:ratio={ratio}:attack=20:release=400[m]")
            amix[0] = "[vmix]"
            amix.append("[m]"); n_in += 1
        for d in p["delar"]:
            for sfx in d["part"].get("sfx", []):
                src = self.resolve(sfx["file"])
                at = sfx.get("at", 0)
                if isinstance(at, str):
                    w = next((w for w in d["words"] if norm(w.text) == norm(at)), None)
                    at = w.start if w else 0
                inputs += ["-i", str(src)]
                fc.append(f"[{n_in}:a]volume={float(sfx.get('gain_db', -6))}dB,adelay={int((d['start']+float(at))*1000)}|{int((d['start']+float(at))*1000)}[sfx{n_in}]")
                amix.append(f"[sfx{n_in}]"); n_in += 1
        target = float(self.settings["qa"].get("mal_lufs", -16))
        fc.append("".join(amix) + f"amix=inputs={len(amix)}:normalize=0:duration=first,loudnorm=I={target}:TP=-1.5:LRA=11[a]")
        out = self.dir / "Exports" / f"{self.kod}_{variant}_v{next_version(self.kod, variant)}.mp4"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
               "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", str(out)]
        self.say(f"  mix: {len(amix)} ljudspår, {ncap} textrutor")
        run(cmd)
        plan_file = out.with_suffix(".plan.json")
        plan_file.write_text(json.dumps({
            "variant": variant, "langd": p["langd"], "warns": self.warns,
            "delar": [{"del": d["del"], "start": d["start"], "langd": d["langd"], "voice_len": d["voice_len"],
                       "shots": [{"clip": s.name, "start": d["start"] + s.start, "dur": s.dur, "in": s.src_in, "why": s.why} for s in d["shots"]],
                       "words": [w.__dict__ for w in d["words"]]} for d in p["delar"]],
            "pauses": [{"del": d["del"], **x} for d in p["delar"] for x in d["part"].get("pauses", [])],
        }, indent=1, ensure_ascii=False))
        self.work = self.dir / ".work"
        self.say(f"KLAR {out.name} ({duration(out):.2f}s)")
        write_laget(self.kod)
        return out


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) < 1:
        print("användning: build <KOD> plan | A | B | all"); return 2
    kod, what = argv[0], (argv[1] if len(argv) > 1 else "all")
    b = Builder(kod)
    variants = list(b.edit["varianter"]) if what in ("all", "plan") else [what]
    rc = 0
    for v in variants:
        if what == "plan":
            print(b.describe(b.plan(v)))
            b.warns.clear()
        else:
            out = b.build(v)
            from .qa import check
            res = check(kod, out.name, write_notes=True)
            for r in res:
                print(f"  QA {r['niva']}: {r['text']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
