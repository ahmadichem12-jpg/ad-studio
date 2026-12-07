---
name: raw-edit
description: "Klipper en videoannons direkt från riktigt råmaterial (kreatörens klipp + ev. voiceover) till färdiga Hook A/B/C med captions, B-roll på rätt ord, A-roll utan stakningar, QA och granskning. Trigger: 'klipp batch X', 'raw edit', 'klipp från råmaterialet'."
---

# Raw edit: från brief och råmaterial till färdiga hooks

Mål: första versionen ska vara så nära klar som möjligt. Hellre en timme till på egen kontroll än att personen hittar felen.

## 0. Läs först
`klipp_batch(kod)` ger flödet, batchens läge, edit-dokumentationen och godkända batcher för samma tagg (facit: läs deras edit.json).

## 1. Brief och råmaterial
- brief.md i batchen: manus (hook V1/V2/V3 + body), vilka klipp som finns, längdtak, noter.
- Råmaterial i raw/ (ladda upp i appen eller `produktion(kod,'hamta',['B001=<länk>'])`). Röstfiler i raw/vo/.

## 2. Se och hör allt innan något klipps
- `produktion(kod,'prep',['probe'])`: längd, upplösning, ljud.
- `produktion(kod,'prep',['sheets'])` och läs varje `raw/overview_*.jpg` (las via appen eller Read): vad visar klippet, var är produkten, ansikten, ljus.
- `produktion(kod,'prep',['transcribe'])` för tal (A-roll) och röstfiler.
- `produktion(kod,'prep',['zoom','B011','6','12','4'])` när något ska landa på ett ord.

## 3. Skriv edit.json
- Varje del (hook, body) har voice (röstfil eller A-roll-tagningar med script) och shots förankrade i ord (`until`), eller `moment:22.75@ordet` för en exakt landning.
- Hook: max 2 klipp, fångar första sekunden. B-roll matchar orden. Byt klipp vid meningsgräns.
- A-roll: bästa tagningen per mening, bort med stakningar; `sync: true` visar personen när hon pratar; hoppklipp täcks med B-roll eller `punch`.
- Captions: script = exakt text; `caption_y` per shot så texten ligger på vägg/golv, aldrig över ansikte/produkt. POV-hook visas hel från första bildrutan automatiskt.
- Ljud: `clip_vol` lågt, `room_tone` om B-rolls saknar ljud, musik via `produktion(kod,'musik',[...])` (kostar) och `music` i edit.json.
- Fakta: brand_words, max_len.

## 4. Plan, bygg, kontrollera
1. `produktion(kod,'plan')` och åtgärda varje WARN.
2. `produktion(kod,'bygg',['A'])` en variant i taget. QA körs automatiskt och lägger noter i appen.
3. Kontaktark på exporten (prep sheets fungerar på Exports också via watch) och läs: rätt text på rätt ställe, rätt klipp på rätt ord.
4. `produktion(kod,'granska',[export])` (kostar) efter personens ja. Kontrollera varje FAIL på en bildruta innan du ändrar, men åtgärda allt som är sant.

## 5. Lämna över
Länk till batchen + kort sammanfattning: vad som följer briefen, vad du valde annorlunda och varför, vad QA hittade, vad som återstår.
Publicera aldrig själv. Generera aldrig röster, musik eller bilder utan ok.
