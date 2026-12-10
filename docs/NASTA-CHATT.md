# Överlämning till nästa chatt (2026-12-10)

Läs först: `docs/RITNING.md` (hur studion ska se ut och fungera, byggt från Ahmads skärmbilder av G Studio, plus status längst ner).

## Vem och vad
- Ahmad (svensktalande, inte tekniker, Windows/PowerShell). Vill ha en egen annonsstudio på egen server med samma funktioner och layout som G Studio (Gabriels verkstad) så han blir oberoende. Vill ha steg-för-steg-hjälp och exakta kommandon att klistra in. Han gör själv allt på servern.
- Inget data ska flyttas från G Studio (hans beslut): bara sättet det fungerar på kopieras. Karaktärer, rum och batcher skapar han nya i sin egen studio.
- G Studio ska INTE stängas av förrän allt han behöver finns i hans studio.
- Lägg aldrig nycklar eller lösenord i chatten. Nycklar läggs i Inställningar → API-nycklar.

## Servern
- Hetzner CPX32, IP 5.222.65.85, domän https://ahmadstudio.se (Loopia DNS), Caddy → Docker (compose, port 8766, data i /opt/studio/data = STUDIO_HOME /data).
- Uppdatera: `cd /opt/studio && git pull && docker compose up -d --build`
- Token: `cat /opt/studio/data/users.json`. Nycklar satta: Anthropic (Max-plan), ElevenLabs, Gemini, Kie.
- MCP för Claude: `https://ahmadstudio.se/mcp?token=<token>` (kopplingen heter "Ahmads" i hans Claude).

## Läget i koden (main, allt pushat)
- Hela webbappen i G Studio-layout (web/app.js, web/create.js, web/style.css, i18n sv/en/no/da).
- Create/Swap video med Kie: studio/video/swap.py, studio/gen.py (modellkatalog + priser + inlärning av verklig kostnad), studio/providers/kie.py.
- Karaktärer/röster/rum/katalog: studio/brandgen.py, studio/brands.py. ElevenLabs röstdesign i studio/providers/elevenlabs.py.
- API: studio/api.py (sektionen "Create / Swap video"). MCP-verktyg: studio/mcp_server.py (swap_ny, swap_tolka, swap_kor, generera_karaktar, rostforslag, importera_produkt, granskning …).
- Testat lokalt med Playwright utan fel. INTE testat mot riktiga Kie/Gemini/ElevenLabs-anrop än: första riktiga testet gör Ahmad på sin server (Catalog-import → karaktär → en 4 s swap).

## Nästa steg
1. Ahmad uppdaterar servern och testar Create. Rätta fel som dyker upp (Kie-svar, Gemini-modellnamn, ElevenLabs röstdesign-endpoint).
2. Kvar att bygga: Mine (TikTok-mining/import av kreatörskonto), Edit-tidslinjen i webben, Headquarters-korten (Meta Ads, Shopify), Swap static, läppsynk i Translations.
3. Sedan: Ahmad bestämmer när G Studio kan stängas av.

## Kie-dokumentation
Kies API-dokument (createTask/recordInfo, filuppladdning, credits, Seedance 2.5/2 fast) ligger sparade i `docs/kie/`. Fler modeller: hämta `https://docs.kie.ai/market/<modell>.md`.
