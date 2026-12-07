"""job.json för en static-batch: 3 varianter (V1/V2/V3) av samma koncept, med prompt, text och layout."""
from __future__ import annotations

DOC = """
# job.json (static)
- kod, tagg, sprak, aspect ("4:5" eller "9:16"), model (valfritt), best (best-of-N, standard 1), images ["photos/ours.png"] (referenser till VÅR produkt, läggs till alla prompts)
- layout: gemensam textlayout: {"mode": "panel|story|photo|overlay", "font": "Inter-Bold", "bg": "#FFFFFF", "color": "#111111", "accent": "#E0202A",
           "headline_size": 96, "body_size": 44, "photo_h": 0.72, "footer": "dinbutik.se"}
- varianter: {"V1": {"prompt": "...", "headline": "...", "body": "...", "intent": "vad bilden måste visa", "base": "photos/base-1.jpg" (valfritt riktigt foto att redigera),
                     "layout": {...} (åsidosätter gemensam), "boxes": {"top": 0.17, "size": 48} (story-läge)}}
- qa_facts: ["ljusen står medvetet i mörker"]  saker domaren inte ska flagga
Text sätts alltid EFTER bildgenereringen (compose) så stavningen blir exakt. Prompten ska säga: ingen text i bilden.
""".strip()


def template_job(kod: str) -> dict:
    return {"kod": kod, "tagg": kod.split("-batch")[0], "sprak": "sv", "aspect": "4:5", "best": 1, "images": [],
            "layout": {"mode": "panel", "font": "Inter-Bold", "bg": "#FFFFFF", "color": "#111111", "accent": "#E0202A",
                       "headline_size": 96, "body_size": 44, "photo_h": 0.72, "footer": ""},
            "varianter": {"V1": {"prompt": "", "headline": "", "body": "", "intent": ""},
                          "V2": {"prompt": "", "headline": "", "body": "", "intent": ""},
                          "V3": {"prompt": "", "headline": "", "body": "", "intent": ""}},
            "qa_facts": []}
