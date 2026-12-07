---
name: watch-video
description: "Titta på en video på riktigt: videomodellen (Gemini) ser rörelse, ljud, tal, text i bild och AI-fel; kontaktark + transkript som kontroll. Använd när en video ska bedömas eller förstås: egen export, konkurrentannons, referens, transkript."
---

# Watch video
- Egen export: `produktion(kod,'granska',[exportfil])` (läge review: PASS/FAIL mot reglerna; FAIL-rader blir anteckningar).
- Beskriv/analysera annan video: `python3 -m studio.video.watch <fil eller länk> --mode describe|ad [--ask "fråga"]` (kör som uppgift).
- Resultatet sparas som `<video>.watch-<läge>.md` bredvid filen och kan läsas med las_batchfil.
- Modellen har fel ibland: kontrollera påståenden på en bildruta innan du ändrar något, men åtgärda allt som är sant.
