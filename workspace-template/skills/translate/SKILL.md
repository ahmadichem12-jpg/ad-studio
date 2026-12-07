---
name: translate
description: "Översätt en godkänd batch till en annan marknad (no, da, fi, de, en): ny batch <KOD>-<LAND> med översatta manus, nya röster och alla varianter byggda. Trigger: 'översätt batch X till norska'."
---

# Översätt batch
1. Alla varianter i originalet bör vara godkända.
2. `produktion(kod,'oversatt',['no','<röst/karaktär>'], godkann_kostnad=True)` efter personens ja (språkmodell + nya röster).
3. Kontrollera den nya batchens plan: `until`-ord i shots pekar på originalspråket; rätta dem i edit.json om de inte hittas (WARN).
4. Språkgranska captions (regler/sprakgranskning.md) och bygg om vid behov.
