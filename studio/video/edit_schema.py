"""edit.json: källan till sanningen för ett klipp. Dokumentation + mall + kontroll."""
from __future__ import annotations

DOC = """
# edit.json (källan till sanningen)

Toppnivå
- kod, tagg, sprak ("sv", "no", ...), format {w, h, fps}, max_len (sekunder, QA varnar), brand_words ["Naro"], product_color
- captions: {style: box|outline|red|none, size, y (0-1, mitten av textblocket), max_chars, font, replace {"tre på": "3 på"}}
- voice_gaps: {word: 0.08, sentence: 0.16, part: 0.10}  luft som lämnas kvar när tystnad klipps bort
- voice_vol (hela rösten), clip_vol (klippens eget ljud under rösten), room_tone {clip, in, gain} (loopas under hela annonsen)
- music: {file: "music/bed.mp3", gain_db: -18, duck_db: -10, in: 0}  (duck = sänkning när rösten talar)
- raw_from: "<annan batchkod>"  (råmaterialet läses från den batchens raw/, används vid översättningar)
- varianter: {"A": ["hookA", "body"], "B": ["hookB", "body"]}  varje variant = en lista av delar i ordning
- delar: {"<namn>": DEL}

DEL
- voice: lista av röstsegment i ordning:
    {"file": "raw/vo/hookA.mp3", "script": "exakt det som sägs", "vol": 1.0, "trim": true}
    {"clip": "A001", "in": 1.2, "out": 4.5, "script": "...", "vol": 1.0}   (A-roll: kreatören pratar i klippet)
  Tom lista = text-only-del (shots måste då ha dur).
- shots: lista i ordning. Varje shot: {"clip": "B001", "in": 2.0, ...} och EN av
    "dur": 2.5            fast längd
    "until": "ett tryck"  slutar när det ordet är klart (ordet söks i delens manus)
    "sync": true          följer röstsegmentet med samma clip/in/out (A-roll)
    (sista shoten fyller alltid ut delen)
  in kan vara "moment:22.75@ett tryck": sekund 22.75 i klippet landar exakt på ordet.
  Valfritt: speed (0.5-2), punch (1.0-1.3 inzoomning), grade (ffmpeg-filter, t.ex. "eq=saturation=1.05"),
  caption_y (0-1, så texten inte ligger över ansikte/produkt), room_gain (0-2, klippets eget ljud), _why (varför detta klipp)
- texts: [{"text": "3 STÄLLEN", "y": 0.2, "size": 76, "bold": true, "from": 0, "to": 3, "style": "box|outline|red"}]
- captions: true/false för delen; caption_full: true visar hela manuset som en text från första bildrutan (POV-hooks får det automatiskt)
- pauses: [{"after": "frågan?", "dur": 0.5}]  tystnad som tillför något (annars klipps all tystnad > voice_gaps bort)
- sfx: [{"file": "raw/sfx/klick.mp3", "at": "ordet" eller 1.2, "gain_db": -6}]
""".strip()


def template_edit(kod: str) -> dict:
    return {
        "kod": kod, "tagg": kod.split("-batch")[0], "sprak": "sv",
        "format": {"w": 1080, "h": 1920, "fps": 30}, "max_len": 45, "brand_words": [], "product_color": "",
        "captions": {"style": "box", "size": 60, "y": 0.70, "max_chars": 22, "replace": {}},
        "voice_gaps": {"word": 0.08, "sentence": 0.16, "part": 0.10},
        "voice_vol": 1.0, "clip_vol": 0.25, "music": None, "room_tone": None,
        "varianter": {"A": ["hookA", "body"]},
        "delar": {
            "hookA": {"voice": [{"file": "raw/vo/hookA.mp3", "script": ""}],
                      "shots": [{"clip": "B001", "in": 0, "_why": ""}], "texts": [], "captions": True},
            "body": {"voice": [{"file": "raw/vo/body.mp3", "script": ""}],
                     "shots": [{"clip": "B002", "in": 0, "_why": ""}], "texts": [], "captions": True},
        },
    }


def validate(e: dict) -> list[str]:
    errs = []
    for k in ("varianter", "delar"):
        if not isinstance(e.get(k), dict) or not e[k]:
            errs.append(f"saknar {k}")
    if errs:
        return errs
    for v, parts in e["varianter"].items():
        if not isinstance(parts, list) or not parts:
            errs.append(f"variant {v}: tom lista av delar")
        for p in parts or []:
            if p not in e["delar"]:
                errs.append(f"variant {v}: delen '{p}' finns inte i delar")
    for name, d in e["delar"].items():
        if not isinstance(d.get("shots"), list) or not d["shots"]:
            errs.append(f"del {name}: inga shots")
        for i, s in enumerate(d.get("shots", [])):
            if "clip" not in s:
                errs.append(f"del {name} shot {i}: saknar clip")
        for i, s in enumerate(d.get("voice", [])):
            if "file" not in s and "clip" not in s:
                errs.append(f"del {name} voice {i}: saknar file eller clip")
            if "clip" in s and ("in" not in s or "out" not in s):
                errs.append(f"del {name} voice {i}: A-roll behöver in och out")
        if not d.get("voice"):
            for i, s in enumerate(d.get("shots", [])):
                if "dur" not in s:
                    errs.append(f"del {name} shot {i}: text-only-del kräver dur på varje shot")
    return errs
