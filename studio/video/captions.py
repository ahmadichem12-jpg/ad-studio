"""Captions och textrutor som PNG (PIL). TikTok-stil: en tät ruta per rad, aldrig en stor rektangel."""
from __future__ import annotations
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from ..config import HOME

FONT_DIRS = [HOME / "fonts", Path("/usr/share/fonts/opentype/inter"), Path("/usr/share/fonts/truetype/inter"),
             Path("/Library/Fonts"), Path.home() / "Library/Fonts", Path("C:/Windows/Fonts")]


def find_font(name: str = "Inter-Bold", size: int = 60) -> ImageFont.FreeTypeFont:
    cands = [name, f"{name}.otf", f"{name}.ttf", "Inter-Bold.otf", "Inter-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf",
             "DejaVuSans-Bold.ttf"]
    for d in FONT_DIRS + [Path("/usr/share/fonts/truetype/dejavu")]:
        for c in cands:
            p = d / c
            if p.exists():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


def wrap_lines(text: str, max_chars: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


def group_words(words: list, max_chars: int) -> list[dict]:
    """Ord med tider -> rader (grupper) med start/slut. Bryter vid meningsslut och max_chars."""
    groups, cur = [], []
    def flush():
        if cur:
            groups.append({"text": " ".join(w.text for w in cur), "start": cur[0].start, "end": cur[-1].end})
    for w in words:
        cand = " ".join(x.text for x in cur + [w])
        if cur and len(cand) > max_chars:
            flush(); cur = []
        cur.append(w)
        if re.search(r"[.!?]$", w.text) and len(" ".join(x.text for x in cur)) >= max_chars * 0.4:
            flush(); cur = []
    flush()
    return groups


def render_text_png(text: str, w: int, h: int, y: float = 0.7, size: int = 60, style: str = "box", font: str = "Inter-Bold",
                    max_chars: int = 22, color: str | None = None, box_color: str | None = None, out: Path | None = None,
                    bold: bool = True, wrap: bool = True) -> Image.Image:
    """En transparent bild (w x h) med texten centrerad kring y (andel av höjden)."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = find_font(font if bold else font.replace("-Bold", "-Medium"), size)
    lines = wrap_lines(text, max_chars) if wrap else text.split("\n")
    pad_x, pad_y, gap = int(size * 0.35), int(size * 0.18), int(size * 0.22)
    line_h = size + pad_y * 2
    total = len(lines) * line_h + (len(lines) - 1) * gap
    top = int(h * y - total / 2)
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=f)
        x0 = (w - tw) / 2
        yy = top + i * (line_h + gap)
        if style == "box":
            d.rounded_rectangle([x0 - pad_x, yy, x0 + tw + pad_x, yy + line_h], radius=int(size * 0.3), fill=box_color or "#FFFFFF")
            d.text((x0, yy + pad_y - size * 0.1), line, font=f, fill=color or "#111111")
        elif style == "red":
            d.rounded_rectangle([x0 - pad_x, yy, x0 + tw + pad_x, yy + line_h], radius=int(size * 0.3), fill=box_color or "#E0202A")
            d.text((x0, yy + pad_y - size * 0.1), line, font=f, fill=color or "#FFFFFF")
        elif style == "bubble":
            d.rounded_rectangle([x0 - pad_x, yy, x0 + tw + pad_x, yy + line_h], radius=int(line_h / 2), fill=box_color or "#FFFFFF")
            d.text((x0, yy + pad_y - size * 0.1), line, font=f, fill=color or "#111111")
        else:  # outline
            d.text((x0, yy + pad_y - size * 0.1), line, font=f, fill=color or "#FFFFFF", stroke_width=max(2, size // 12), stroke_fill="#000000")
    if out:
        img.save(out)
    return img
