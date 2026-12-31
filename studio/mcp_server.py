"""MCP-servern: samma verktygsnamn som du är van vid, så Claude kan jobba i din studio direkt.
stdio:  python -m studio.cli mcp      http: monteras på /mcp i webbappen (Authorization: Bearer <token>)."""
from __future__ import annotations
import json
from typing import Any
from mcp.server.mcpserver import MCPServer
from . import service as S, workspace as W, jobs, tasks, knowledge as K, publish as PUB
from .config import load_settings
from .video.edit_schema import DOC as EDIT_DOC
from .statics.job_schema import DOC as JOB_DOC

INSTRUKTIONER = """Det här är din egen annonsverkstad (Video Lab och Static Lab). Svara på svenska.
BÖRJA med starta(tagg) före allt annonsarbete: husregler, kunskapskarta, produktprofil och research.
Tänkandet gör du själv. Produktionen gör studion: produktion(kod, steg). Ska en video klippas: klipp_batch(kod) först.
En batch heter t.ex. P007-batch1; batch_lage ger hela läget. Ändringar görs via anteckningar (lagg_anteckning) och gor_anteckningarna.
Create/Swap video: swap_ny -> swap_tolka -> (läs planen) -> swap_kor(godkann_kostnad=True). Hel video med flera scener: flera_ny -> flera_valj -> flera_kor(steg="tolka") -> (läs planerna) -> flera_kor(steg="kor", godkann_kostnad=True). Karaktärer, rum och katalog: kort, generera_karaktar, rostforslag, importera_produkt.
Inget som kostar credits utan att personen sagt ja. Länka alltid till resultatet (fältet "lank")."""

server = MCPServer(load_settings()["studio_namn"], instructions=INSTRUKTIONER)


def J(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, indent=1, default=str)


@server.tool(description="Vem du är i studion och vad din roll får göra. Kör först.")
def vem_ar_jag() -> str:
    return J(S.whoami())


@server.tool(description="BÖRJA HÄR före allt annonsarbete. Husregler, karta över all kunskap (regler, skills, produkter, guldmanus) och, med tagg, produktprofil och research.")
def starta(tagg: str = "") -> str:
    return J(S.starta(tagg))


@server.tool(description="Batcher i Video Lab (lab='video') eller Static Lab (lab='static'), nyast först. sok filtrerar på kod.")
def lista_batcher(lab: str = "video", max_antal: int = 30, sok: str = "") -> str:
    return J(W.list_batches(lab, sok, max_antal))


@server.tool(description="Skapa en ny batch (<TAGG>-batch<nr>). Utan kod: nästa lediga nummer för taggen. tagg får även vara 'P009 batch 2' eller 'norwik 2'; finns batchen öppnas den (fanns=true). brief = brief.md.")
def ny_batch(tagg: str, kod: str = "", lab: str = "video", brief: str = "") -> str:
    return J(W.create_batch(kod, lab, brief) if kod else W.open_or_create(tagg, lab, brief))


@server.tool(description="Hela läget för en batch: varianter och versioner, filer, anteckningar, godkännanden, jobb, publicering och LÄGET.md. Läs innan du ändrar något.")
def batch_lage(kod: str, lab: str = "video") -> str:
    return J(W.batch_state(kod, lab))


@server.tool(description="Filerna i en batch (namn, kB, ändrad). mapp = undermapp, t.ex. 'raw' eller 'Exports'.")
def batchfiler(kod: str, lab: str = "video", mapp: str = "") -> str:
    return J(W.files(kod, lab, mapp))


@server.tool(description="Läs en textfil i en batch: edit.json, brief.md, LÄGET.md, job.json, en plan (Exports/<namn>.plan.json), en granskning (.watch-review.md) eller transkription.")
def las_batchfil(kod: str, fil: str, lab: str = "video") -> str:
    return W.read_file(kod, fil, lab)


@server.tool(description="Skriv (skapa eller ersätt) en textfil i en batch, t.ex. edit.json inför ett bygge, brief.md eller job.json. JSON kontrolleras; förra versionen sparas som <fil>.prev.")
def skriv_batchfil(kod: str, fil: str, innehall: str, lab: str = "video") -> str:
    return J(W.write_file(kod, fil, innehall, lab))


@server.tool(description="Dokumentationen för edit.json (video) och job.json (static).")
def dokumentation(vilken: str = "edit") -> str:
    return EDIT_DOC if vilken == "edit" else JOB_DOC


@server.tool(description="START för att klippa en videoannons. Ger flödet som MÅSTE följas, batchens läge, edit-dokumentationen och godkända batcher för samma tagg som facit. Kör alltid först när något ska klippas, byggas om eller ändras.")
def klipp_batch(kod: str) -> str:
    return J(S.klipp_batch(kod))


@server.tool(description="Kör ett produktionssteg på servern (rendera, QA, granska, röst, musik, översätt, statics). steg='' ger listan. Allt som kostar credits kräver godkann_kostnad=True efter att personen sagt ja. Returnerar ett jobb-id; följ det med jobbstatus.")
def produktion(kod: str, steg: str, argument: list[str] | None = None, lab: str = "video", godkann_kostnad: bool = False) -> str:
    return J(S.produktion(kod, steg, argument, lab, godkann_kostnad))


@server.tool(description="Vad som körs just nu (jobbfältet), och för en batch: dess jobb och slutet av jobbloggen.")
def jobbstatus(kod: str = "", lab: str = "video", rader: int = 40) -> str:
    return J(S.jobbstatus(kod, lab, rader))


@server.tool(description="Lägg en anteckning på en variant, precis som i appen. fil = exportens filnamn. sekund = var i videon. Static: x och y (0-1 från övre vänstra hörnet).")
def lagg_anteckning(kod: str, fil: str, text: str, lab: str = "video", sekund: float = 0, x: float | None = None, y: float | None = None) -> str:
    return J(W.add_note(kod, fil, text, lab, sekund, x, y, av="Claude"))


@server.tool(description="Ändra en anteckning: status 'open' eller 'done', ny text, eller ett svar.")
def andra_anteckning(kod: str, anteckning_id: str, lab: str = "video", status: str = "", text: str = "", svar: str = "") -> str:
    return J(W.update_note(kod, anteckning_id, lab, status, text, svar, av="Claude"))


@server.tool(description="Godkänn (eller ta bort godkännandet för) en variant/version. Publicering görs i appen eller med publicera.")
def godkann(kod: str, fil: str, godkand: bool = True, lab: str = "video") -> str:
    return J(W.approve(kod, fil, godkand, lab, av="Claude"))


@server.tool(description="Knappen 'Gör anteckningarna': en Claude på servern gör alla öppna anteckningar (klipper om, genererar om) och lägger nya versioner. Statics kostar credits: kör först utan godkann_kostnad.")
def gor_anteckningarna(kod: str, lab: str = "video", godkann_kostnad: bool = False) -> str:
    return J(S.gor_anteckningarna(kod, lab, godkann_kostnad, av="Claude"))


@server.tool(description="Publicera en batch (alla varianter måste vara godkända): filerna kopieras till publicerat/, webhook och Notion om de är inställda.")
def publicera(kod: str, lab: str = "video") -> str:
    return J(PUB.queue(kod, lab, av="Claude"))


@server.tool(description="Radera en batch (flyttas till papperskorgen, går att ångra).")
def radera_batch(kod: str, lab: str = "video") -> str:
    return J(W.delete_batch(kod, lab))


@server.tool(description="Låt en Claude på servern göra en hel uppgift i bakgrunden med studions skills och filer (t.ex. 'klipp batch P007-batch1'). skill = namn från lista_skills. Inget som kostar credits startas utan godkann_kostnad=True. modell: opus, sonnet eller haiku. Returnerar ett uppgift-id; följ det med uppgift_status.")
def kor_uppgift(uppgift: str, skill: str = "", kod: str = "", lab: str = "video", modell: str = "opus", godkann_kostnad: bool = False, fortsatt: str = "") -> str:
    return J(tasks.run(uppgift, skill, kod, lab, modell, godkann_kostnad, fortsatt))


@server.tool(description="Läget för en uppgift från kor_uppgift: status, vad Claude gjort (verktyg), svaret och länken. Utan id: de senaste 10.")
def uppgift_status(uppgift_id: str = "", hela_svaret: bool = False) -> str:
    if not uppgift_id:
        return J(tasks.recent())
    t = tasks.get(uppgift_id) or {"fel": "finns inte"}
    if not hela_svaret and t.get("svar"):
        t["svar"] = t["svar"][:3000]
    return J(t)


@server.tool(description="Stoppa en uppgift som körs (från kor_uppgift) eller ett jobb (från produktion).")
def stoppa_uppgift(uppgift_id: str) -> str:
    return J(tasks.stop(uppgift_id) if (tasks.get(uppgift_id)) else jobs.stop(uppgift_id))


@server.tool(description="Produktprofilerna (tagg + brand). Läs en med las_produkt.")
def lista_produkter() -> str:
    return J(K.list_products())


@server.tool(description="Produktprofilen för en tagg: produkt, brand-kit, får/får inte sägas. Saknas den får du mallen.")
def las_produkt(tagg: str) -> str:
    return K.read_product(tagg)


@server.tool(description="Skriv/uppdatera en produktprofil: produkter/<tagg>-<brand>.md.")
def skriv_produkt(tagg: str, brand: str, innehall: str) -> str:
    from .config import HOME
    p = HOME / "produkter" / f"{tagg}-{brand}.md"
    p.write_text(innehall)
    return J({"ok": True, "fil": p.name})


# ---- Create / Swap video och generering (Kie) ----
@server.tool(description="Create / Swap video, steg 1: lägg ett klipp som ska swappas (person, miljö eller produkt byts, allt annat står kvar). kalla = länk (TikTok/Instagram/YouTube/direkt), sökväg i arbetsytan eller 'library:<KOD>/Exports/<fil>'. val = {karaktar: kort-id, rum: kort-id, produkter: [kort-id]}. Utan kod skapas en ny batch för taggen. Gratis. Returnerar swappen med uppskattad kostnad.")
def swap_ny(tagg: str, kalla: str, onskan: str, kod: str = "", start: float = 0, slut: float = 0, val: dict | None = None,
            modell: str = "bytedance/seedance-2-mini", sekunder: int = 4) -> str:
    from .video import swap as SW
    kod = kod or W.create_batch(W.next_batch_kod(tagg), "video", f"# Create / Swap\n\n{onskan}\n")["kod"]
    return J(SW.new_swap(kod, kalla, onskan, start, slut or None, val, modell, sekunder))


@server.tool(description="Swap steg 2: tolka klippet (Gemini ser det) och skriv planen Person/Miljö/Produkt/Står kvar + prompterna. Under 1 credit. Körs som jobb; läs planen med swap_lage och ändra den med swap_andra innan du kör.")
def swap_tolka(kod: str, swap_id: str) -> str:
    from .video import swap as SW
    SW.load(kod, swap_id)
    j = jobs.start_module(f"tolka swap {swap_id}", "studio.video.swap", [kod, swap_id, "tolka"], kod=kod, lab="video", kostnad="Gemini ca 0,5 credit", steg="swap_tolka")
    return J({"status": "startad", "jobb_id": j["id"]})


@server.tool(description="Swap steg 3–5: startbild (Nano Banana 3), video (Seedance) och QA (Gemini). KOSTAR credits (se swap_lage: kostnad.uppskattad). Kräver godkann_kostnad=True efter att personen sagt ja. Resultatet hamnar i Review.")
def swap_kor(kod: str, swap_id: str, godkann_kostnad: bool = False) -> str:
    from .video import swap as SW
    s = SW.load(kod, swap_id)
    if not godkann_kostnad:
        return J({"status": "kräver godkännande", "kostnad": SW.estimate_for(s), "hur": "fråga personen; kör igen med godkann_kostnad=True"})
    if jobs.running_for(kod):
        return J({"status": "upptagen", "jobb": jobs.running_for(kod)})
    j = jobs.start_module(f"swap {swap_id}", "studio.video.swap", [kod, swap_id, "kor"], kod=kod, lab="video", kostnad=f"ca {s['kostnad']['uppskattad']} credits", steg="swap")
    return J({"status": "startad", "jobb_id": j["id"]})


@server.tool(description="Läget för en swap (plan, analys, status, kostnad, QA) eller, utan swap_id, alla swappar för taggen/batchen.")
def swap_lage(kod: str = "", swap_id: str = "", tagg: str = "") -> str:
    from .video import swap as SW
    return J(SW.load(kod, swap_id) if swap_id else SW.list_swaps(tagg, kod))


@server.tool(description="Ändra en swap innan den körs: onskan, val, modell, sekunder, eller plan (t.ex. plan={'prompt_video': '...'}). Status: 'godkand' eller 'avbojd' efter granskning.")
def swap_andra(kod: str, swap_id: str, onskan: str = "", val: dict | None = None, modell: str = "", sekunder: int = 0, plan: dict | None = None, status: str = "") -> str:
    from .video import swap as SW
    if status:
        return J(SW.set_status(kod, swap_id, status, av="Claude"))
    return J(SW.update(kod, swap_id, onskan=onskan or None, val=val, modell=modell or None, sekunder=sekunder or None, plan=plan))


@server.tool(description="GRATIS: använd swappens startbild med mjuk inzoomning i stället för AI-video. För scener där inget rör sig. zoom 0.03 = 3 %, 0 = helt still. Är det en scen i en hel video sätts videon ihop igen.")
def swap_stillbild(kod: str, swap_id: str, zoom: float = 0.03) -> str:
    from .video import swap as SW, multi as MU
    if jobs.running_for(kod):
        return J({"status": "upptagen", "jobb": jobs.running_for(kod)})
    s = SW.stillbild(kod, swap_id, zoom, log=lambda *_: None)
    if s.get("flera"):
        MU.starta(kod, s["flera"]["id"], "satt")
    return J(s)


@server.tool(description="Flera delar, steg 1: byt flera scener i en HEL video, resten och originalljudet står kvar. kalla = länk, sökväg eller 'library:<KOD>/Exports/<fil>'. Hittar scenerna och returnerar dem med nr, start, slut och pris. Gratis.")
def flera_ny(tagg: str, kalla: str, onskan: str = "", kod: str = "", val: dict | None = None, modell: str = "bytedance/seedance-2-mini") -> str:
    from .video import multi as MU
    kod = kod or W.create_batch(W.next_batch_kod(tagg), "video", f"# Create / Swap\n\n{onskan}\n")["kod"]
    return J(MU.new(kod, kalla, onskan, val, modell))


@server.tool(description="Flera delar, steg 2: välj scener (nr från flera_ny, 1 = första). onskan och val gäller alla valda, onskan_per_scen = {nr: text}. Scener över 15 s måste delas först: dela_vid = sekund. ihop_nr slår ihop en scen med nästa. Gratis.")
def flera_valj(kod: str, flera_id: str, scener: list[int] | None = None, onskan: str = "", val: dict | None = None, modell: str = "",
               onskan_per_scen: dict | None = None, dela_vid: float = 0, ihop_nr: int = 0) -> str:
    from .video import multi as MU
    if jobs.running_for(kod):
        return J({"status": "upptagen", "jobb": jobs.running_for(kod)})
    if dela_vid:
        return J(MU.dela(kod, flera_id, dela_vid))
    if ihop_nr:
        return J(MU.sla_ihop(kod, flera_id, ihop_nr - 1))
    return J(MU.valj(kod, flera_id, [int(n) - 1 for n in scener or []], onskan or None, val, modell or None, {int(k) - 1: v for k, v in (onskan_per_scen or {}).items()}))


@server.tool(description="Flera delar, steg 3-4. steg='tolka' skriver planen per scen (under 1 credit per scen). steg='kor' gör scenerna och sätter ihop videon: KOSTAR credits och kräver godkann_kostnad=True efter att personen sagt ja. steg='satt' sätter ihop igen (gratis), t.ex. när en scen gjorts om med swap_kor.")
def flera_kor(kod: str, flera_id: str, steg: str = "tolka", godkann_kostnad: bool = False) -> str:
    from .video import multi as MU
    if steg not in ("tolka", "kor", "satt"):
        raise ValueError("steg = tolka, kor eller satt")
    m = MU.load(kod, flera_id)
    if steg == "kor" and not godkann_kostnad:
        return J({"status": "kräver godkännande", "kostnad": m["kostnad"], "hur": "fråga personen; kör igen med godkann_kostnad=True"})
    if jobs.running_for(kod):
        return J({"status": "upptagen", "jobb": jobs.running_for(kod)})
    return J({"status": "startad", "jobb_id": MU.starta(kod, flera_id, steg)["id"]})


@server.tool(description="Läget för en hel video (scener, planer, pris kvar, status) eller, utan flera_id, alla för taggen/batchen. status='godkand' eller 'avbojd' efter granskning.")
def flera_lage(kod: str = "", flera_id: str = "", tagg: str = "", status: str = "") -> str:
    from .video import multi as MU
    if not flera_id:
        return J(MU.lista(tagg, kod))
    return J(MU.set_status(kod, flera_id, status, "Claude") if status else MU.load(kod, flera_id))


@server.tool(description="Modellkatalog för AI-generering med priser i Kie-credits (1 credit = 0,005 USD): videomodeller (Seedance) och bildmodell (Nano Banana 3).")
def modeller() -> str:
    from . import gen
    return J(gen.catalog())


@server.tool(description="Brandets kort: characters, rooms, personas eller catalog för en tagg (id, namn, beskrivning, bilder, fält). Dessa används i swappar (val).")
def kort(tagg: str, typ: str = "characters") -> str:
    from . import brands as BR
    return J(BR.read_cards(tagg, typ))


@server.tool(description="Skapa en karaktär: kortet skapas och ett karaktärsark (3 paneler) + ansiktsbild genereras med Nano Banana 3 (ca 10 credits). Kräver godkann_kostnad=True. Granskas sedan i Characters.")
def generera_karaktar(tagg: str, beskrivning: str, namn: str = "", godkann_kostnad: bool = False) -> str:
    from . import brandgen as BG, gen
    est = gen.estimate_image("nano-banana-3", "2K")["credits"] + gen.estimate_image("nano-banana-3", "1K")["credits"]
    if not godkann_kostnad:
        return J({"status": "kräver godkännande", "credits": est})
    c = BG.new_card(tagg, "characters", namn, beskrivning, {"status": "genereras"})
    j = jobs.start_module(f"karaktar {c['id']}", "studio.brandgen", [tagg, "karaktar", c["id"]], kostnad=f"ca {est:g} credits", steg="karaktar")
    return J({"status": "startad", "jobb_id": j["id"], "kort": c["id"]})


@server.tool(description="Tre röstförslag (A/B/C) för en karaktär med ElevenLabs röstdesign. Personen lyssnar i appen (Characters) och väljer; valet sparas som röst på kontot och i roster.json.")
def rostforslag(tagg: str, kort_id: str, extra: str = "") -> str:
    from . import brandgen as BG
    BG._get_card(tagg, "characters", kort_id)
    j = jobs.start_module(f"rost {kort_id}", "studio.brandgen", [tagg, "rost", kort_id, *([extra] if extra else [])], kostnad="ElevenLabs röstdesign", steg="rost")
    return J({"status": "startad", "jobb_id": j["id"]})


@server.tool(description="Importera en produkt till Catalog från en produktsida (Shopify eller annan): bilder, namn, pris, text. Gratis. Skriver produktprofilen om ingen finns.")
def importera_produkt(tagg: str, url: str) -> str:
    from . import brandgen as BG
    c = BG.new_card(tagg, "catalog", "", "", {"länk": url}, status="genereras")
    j = jobs.start_module(f"importera {c['id']}", "studio.brandgen", [tagg, "importera", c["id"], url], kostnad="gratis", steg="importera")
    return J({"status": "startad", "jobb_id": j["id"], "kort": c["id"]})


@server.tool(description="Allt som väntar på granskning (Review): swappar att granska, karaktärer/rum/produktark i utkast.")
def granskning(tagg: str = "") -> str:
    from .video import swap as SW
    from . import brands as BR
    items = [{"typ": "swap", **s} for s in SW.list_swaps(tagg) if s["status"] in ("att_granska", "godkand", "avbojd") and not s.get("flera")]
    from .video import multi as MU
    items += [{"typ": "flera", **m} for m in MU.lista(tagg) if m["har_resultat"] and m["status"] in ("att_granska", "godkand", "avbojd")]
    for b in BR.list_brands():
        if tagg and b["tagg"] != tagg:
            continue
        for kind in ("characters", "rooms", "catalog"):
            for c in BR.read_cards(b["tagg"], kind):
                if c.get("falt", {}).get("status") in ("utkast", "fel"):
                    items.append({"typ": kind, "tagg": b["tagg"], "id": c["id"], "namn": c["namn"], "status": c["falt"]["status"]})
    return J(items)


@server.tool(description="Läs husreglerna. vilken: annonsregler (kärnan, läs alltid först), ljud, ai, oversattning, copywriting, statics, sprakgranskning, beslut.")
def las_regler(vilken: str = "annonsregler") -> str:
    return K.rules(vilken)


@server.tool(description="Lägg till en regel (en rad) i en regelfil, med källa (t.ex. 'anteckning abc123 i P007-batch1'). Gör det bara när personen godkänt regeln.")
def lagg_regel(vilken: str, regel: str, kalla: str = "") -> str:
    return J({"ok": True, "fil": K.append_rule(vilken, regel, kalla)})


@server.tool(description="Research för en tagg: kundens röst (voc.md), koncept, analyser. Utan fil: listan. Med fil: innehållet.")
def las_research(tagg: str, fil: str = "") -> str:
    return K.read_research(tagg, fil) if fil else J(K.list_research(tagg))


@server.tool(description="Skriv en researchfil: research/<tagg>/<fil>.")
def skriv_research(tagg: str, fil: str, innehall: str) -> str:
    from .config import HOME
    p = HOME / "research" / tagg / fil
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(innehall)
    return J({"ok": True, "fil": f"{tagg}/{fil}"})


@server.tool(description="Skills (arbetsflöden) i studion, med beskrivning. Läs en med las_skill.")
def lista_skills() -> str:
    return J(K.list_skills())


@server.tool(description="Läs en skill (SKILL.md) eller en av dess referensfiler, t.ex. las_skill('ad-editing', 'references/house-rules.md').")
def las_skill(namn: str, fil: str = "SKILL.md") -> str:
    return K.read_skill(namn, fil)


@server.tool(description="Guldmanusen: dina bästa annonsmanus per tagg och format. Utan argument: README med regeln. Med tagg: listan. Med fil: manuset.")
def guldmanus(tagg: str = "", fil: str = "") -> str:
    r = K.gold(tagg, fil)
    return r if isinstance(r, str) else J(r)


@server.tool(description="Sök i all kunskap (regler, skills, produkter, research, guldmanus) efter ett ord eller en fras.")
def sok_kunskap(ord: str, max_traffar: int = 12) -> str:
    return J(K.search(ord, max_traffar))


@server.tool(description="Saldo hos leverantörerna (ElevenLabs, Kie m.fl.) och vad som körs just nu.")
def credits() -> str:
    return J(S.credits())


@server.tool(description="Inställningar: språk, modell per funktion, vilka nycklar som finns (aldrig värdena). Ändra modell: installningar(funktion='tts', provider='openai', model='gpt-4o-mini-tts').")
def installningar(funktion: str = "", provider: str = "", model: str = "", sprak: str = "") -> str:
    from .config import save_settings
    s = load_settings()
    if funktion:
        s["modeller"][funktion] = {"provider": provider or s["modeller"].get(funktion, {}).get("provider", ""), "model": model}
    if sprak:
        s["sprak"] = sprak
    if funktion or sprak:
        save_settings(s)
    return J(S.settings_public())


if __name__ == "__main__":
    server.run("stdio")
