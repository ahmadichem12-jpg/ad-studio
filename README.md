# Studio: din egen annonsverkstad

Video Lab + Static Lab + kunskap (regler, skills, produkter, research) + MCP-server, så att Claude kan jobba i **din** studio
precis som i en extern studio, men allt ligger hos dig: filerna, reglerna, nycklarna och valet av AI-modeller.

```
Webbapp  http://localhost:8766        granska, anteckna, godkänn, publicera, inställningar, språk
MCP      http://localhost:8766/mcp    Claude kopplas hit (samma verktygsnamn: starta, klipp_batch, produktion, ...)
Arbetsyta ~/Studio                    regler/ skills/ produkter/ research/ guldmanus/ edits/ statics/ publicerat/
```

## Starta

**Egen dator (Mac/Linux):** kräver Python 3.11+ och ffmpeg (`brew install ffmpeg`).
```bash
./studio.sh
```
Öppna http://localhost:8766. Första starten skapar arbetsytan `~/Studio` med regelmallar och skills.

**Server (Docker):**
```bash
STUDIO_TOKEN=valfri-hemlig-sträng docker compose up -d
```
Lägg en HTTPS-proxy framför (Caddy: `studio.dindomän.se { reverse_proxy localhost:8766 }`) och sätt adressen under Inställningar → Adress.
Med `STUDIO_TOKEN` satt kräver webben och MCP:n token (`python -m studio.cli token` skapar en ny).

## Koppla Claude
- **claude.ai / Claude-appen:** Inställningar → Kopplingar → lägg till MCP-server med adressen `https://…/mcp` (header `Authorization: Bearer <token>`).
- **Claude Code:** `claude mcp add --transport http studio https://…/mcp --header "Authorization: Bearer <token>"`
- **Lokalt utan server (stdio):** `claude mcp add studio -- python -m studio.cli mcp`

Sedan: "starta P007", "klipp batch P007-batch1", "gör anteckningarna i P007-batch1", "översätt P007-batch1 till norska".

## AI-modeller
Under Inställningar väljer du leverantör och modell per funktion (text, syn, video, översättning, röst, transkribering, musik, ljudeffekter, bild, domare, agent)
och klistrar in nycklar. Stöd i dag: Anthropic, Google Gemini, OpenAI, ElevenLabs, Kie.ai, lokal faster-whisper, Claude Code-CLI som agent.
Ny leverantör = en fil i `studio/providers/` (se `base.py`).

Utan nycklar fungerar allt som är gratis: rendering, captions, QA, kontaktark, anteckningar, godkännanden, publicering (ordtider fördelas då jämnt över manuset).

## Flödet för en video
1. Batch `P007-batch1` med brief.md, råmaterial i `raw/`, röster i `raw/vo/` (TTS via `produktion(kod,'rost',...)`).
2. `edit.json` = källan till sanningen (dokumentation: `python -c "from studio.video.edit_schema import DOC; print(DOC)"` eller MCP `dokumentation`).
3. `plan` (gratis) → `bygg` (ffmpeg, en variant i taget) → automatisk QA → `granska` (videomodell) → anteckningar i appen → "Gör anteckningarna" (en Claude på servern) → godkänn → publicera.
4. `oversatt` ger en ny batch `<KOD>-NO` med översatt manus, nya röster och alla varianter byggda.

## Static Lab
`job.json` med 3 varianter → `static_kostnad` → `static_generera` (bildmodell, best-of-N med domare) → text sätts efteråt i brandets typsnitt (`compose`) → `static_qa` → anteckningar med x/y i bilden.

## Kommandorad
```bash
python -m studio.video.build P007-batch1 plan|A|all
python -m studio.video.qa P007-batch1 P007-batch1_A_v1.mp4
python -m studio.video.watch P007-batch1 P007-batch1_A_v1.mp4 --mode review
python -m studio.video.voices P007-batch1 say <röst> "Text" hookA
python -m studio.video.translate P007-batch1 no
python -m studio.statics.generate P007-batch2 --cost
python -m studio.cli notes video P007-batch1 list
```

## Struktur
```
studio/            paketet: api.py (webb/REST), mcp_server.py, service.py, workspace.py, jobs.py, tasks.py, knowledge.py, publish.py
studio/providers/  AI-leverantörer      studio/video/  probe, build, captions, qa, watch, voices, music, translate, prep
studio/statics/    job_schema, compose, generate, qa    web/  appen (index.html, app.js, i18n/)
workspace-template/  det som kopieras till ~/Studio första gången (regler, skills, mallar)
```
