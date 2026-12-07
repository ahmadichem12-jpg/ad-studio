---
name: static-lab
description: "Gör en static ad för vårt brand av ett koncept, en konkurrents annons, en skärmdump eller en idé: 3 varianter (V1/V2/V3) med bildmodell, text satt efteråt i brandets typsnitt, domare och QA-noter i Static Lab. Trigger: 'static lab', 'gör en static', 'kopiera den här annonsen som static'."
---

# Static Lab

## 0. Läs först
`regler/annonsregler.md`, `regler/statics.md`, `regler/ai.md`, produktprofilen (brand-kit: färger, typsnitt, ton) och `research/<tagg>/voc.md`.

## 1. Batch
`ny_batch(tagg, lab='static', brief=...)`. En batch = ett koncept, tre varianter som skiljer sig i både bild och rubrik.
Lägg originalet (om det finns) som `reference.png` i batchen (ladda upp i appen). Riktiga produktfoton i `photos/` och i `images` i job.json.

## 2. brief.md
Format, varför den stoppar scrollen, vem den pratar till, awareness, hypotes (OM [format+vinkel] SÅ [mått] EFTERSOM [insikt]), översättningstabell original → vår version.

## 3. job.json (dokumentation: `dokumentation('job')`)
Per variant: prompt (scenen som ett mobilfoto, produkten exakt, ingen text i bilden), headline, body, intent, ev. base (riktigt foto att redigera).
Layout: panel (foto + textpanel), story (9:16 med textrutor), overlay eller photo.

## 4. Kostnad och generering
`produktion(kod,'static_kostnad')` först, visa kostnaden, generera med `produktion(kod,'static_generera',[...], godkann_kostnad=True)` efter ja. best-of-3 ger bättre träff.
Bara text ändrad: `produktion(kod,'static_komponera',['V1','photos/V1_v1.png'])` är gratis.

## 5. Kontrollera innan personen ser bilderna
`produktion(kod,'static_qa')` (kostar lite). Läs varje bild: stavning, produkt exakt, text aldrig över produkten, safe zone, kongruens rubrik/bild/annonstext, inga AI-fel. Förklara varje version i changes.json.

## Apply (Gör anteckningarna)
Läs öppna anteckningar (x/y i bilden), ändra job.json för berörda varianter, generera bara dem, svara på varje anteckning.
