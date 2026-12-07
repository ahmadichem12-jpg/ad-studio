"""Text på bilden (exakt stavning, brandets typsnitt och färger). Lägen: panel (foto överst, textpanel under),
story (9:16-foto med textrutor), photo (bara fotot), overlay (text direkt på fotot med skugga)."""
from __future__ import annotations
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from ..video.captions import find_font, wrap_lines

SIZES = {"4:5": (1080, 1350), "9:16": (1080, 1920), "1:1": (1080, 1080)}


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    r = max(w / img.width, h / img.height)
    im = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def _draw_lines(d, lines, font, x, y, color, line_gap=1.15, align="center", W=1080):
    for ln in lines:
        tw = d.textlength(ln, font=font)
        xx = (W - tw) / 2 if align == "center" else x
        d.text((xx, y), ln, font=font, fill=color)
        y += font.size * line_gap
    return y


def compose(photo: str | Path, out: str | Path, headline: str = "", body: str = "", layout: dict | None = None,
            aspect: str = "4:5", boxes: dict | None = None) -> Path:
    L = {"mode": "panel", "font": "Inter-Bold", "font_body": "Inter-Medium", "bg": "#FFFFFF", "color": "#111111", "accent": "#E0202A",
         "headline_size": 96, "body_size": 44, "photo_h": 0.72, "footer": "", "pad": 60, **(layout or {})}
    W, H = SIZES.get(aspect, SIZES["4:5"])
    src = Image.open(photo).convert("RGB")
    canvas = Image.new("RGB", (W, H), L["bg"])
    d = ImageDraw.Draw(canvas)
    mode = L["mode"]
    hl_font = find_font(L["font"], int(L["headline_size"]))
    body_font = find_font(L.get("font_body", "Inter-Medium"), int(L["body_size"]))
    hl_lines = headline.split("\n") if "\n" in headline else wrap_lines(headline, 20)
    body_lines = wrap_lines(body, 40) if body else []
    if mode == "photo":
        canvas = _cover(src, W, H)
    elif mode == "panel":
        footer_h = 70 if L.get("footer") else 0
        need = (len(hl_lines) * hl_font.size * 1.08 + (len(body_lines) * body_font.size * 1.25 + 14 if body_lines else 0)
                + L["pad"] * 1.2 + footer_h)
        ph = min(int(H * float(L["photo_h"])), int(H - need))  # fotot krymper om texten inte får plats
        canvas.paste(_cover(src, W, ph), (0, 0))
        y = ph + L["pad"] * 0.6
        y = _draw_lines(d, hl_lines, hl_font, L["pad"], y, L["color"], 1.08)
        if body_lines:
            y = _draw_lines(d, body_lines, body_font, L["pad"], y + 14, L["color"], 1.25)
        if L.get("footer"):
            f = find_font(L.get("font_body", "Inter-Medium"), 30)
            d.text(((W - d.textlength(L["footer"], font=f)) / 2, H - 52), L["footer"], font=f, fill=L["accent"])
    elif mode == "story":
        canvas = _cover(src, W, H)
        d = ImageDraw.Draw(canvas)
        B = {"top": 0.17, "size": 48, "bg": "#FFFFFF", "color": "#111111", **(boxes or {})}
        f = find_font(L["font"], int(B["size"]))
        y = int(H * float(B["top"]))
        groups = [g.split("\n") for g in headline.split("\n\n")] if headline else []
        for g in groups:
            for ln in g:
                tw = d.textlength(ln, font=f)
                px, py = int(B["size"] * 0.35), int(B["size"] * 0.2)
                x0 = (W - tw) / 2
                d.rounded_rectangle([x0 - px, y, x0 + tw + px, y + f.size + py * 2], radius=int(B["size"] * 0.3), fill=B["bg"])
                d.text((x0, y + py - f.size * 0.1), ln, font=f, fill=B["color"])
                y += f.size + py * 2 + int(B["size"] * 0.25)
            y += int(B["size"] * 0.6)
    elif mode == "overlay":
        canvas = _cover(src, W, H)
        shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        band = int(H * 0.5)
        for i in range(0, band):  # mörkast längst ner, tonar ut uppåt
            a = int(180 * (1 - i / band) ** 1.6)
            sd.line([(0, H - 1 - i), (W, H - 1 - i)], fill=(0, 0, 0, a))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), shade).convert("RGB")
        d = ImageDraw.Draw(canvas)
        y = H - L["pad"] - (len(hl_lines) * hl_font.size * 1.08) - (len(body_lines) * body_font.size * 1.25 + 20 if body_lines else 0)
        y = _draw_lines(d, hl_lines, hl_font, L["pad"], y, "#FFFFFF", 1.08)
        if body_lines:
            _draw_lines(d, body_lines, body_font, L["pad"], y + 10, "#F2F2F2", 1.25)
    canvas.save(out, quality=95)
    return Path(out)


if __name__ == "__main__":
    # python -m studio.statics.compose <KOD> V1 photos/V1_v1.png  -> ny version i Exports
    import json
    from ..workspace import batch_dir, next_version, write_laget
    kod, var, photo = sys.argv[1:4]
    d = batch_dir(kod, "static")
    job = json.loads((d / "job.json").read_text())
    v = job["varianter"][var]
    out = d / "Exports" / f"{kod}_{var}_v{next_version(kod, var, 'static')}.png"
    compose(d / photo, out, v.get("headline", ""), v.get("body", ""), {**job.get("layout", {}), **v.get("layout", {})}, job.get("aspect", "4:5"), v.get("boxes"))
    write_laget(kod, "static")
    print(f"KLAR Exports/{out.name}")
