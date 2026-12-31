"""Webbappen och REST-API:t (FastAPI). MCP-servern monteras på /mcp."""
from __future__ import annotations
import contextlib, json, mimetypes
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Depends, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .config import ensure_home, HOME, WEB_DIR, load_settings, save_settings, set_key, keys_status, users, get_key
from . import workspace as W, jobs, tasks, knowledge as K, publish as PUB, service as S, brands as BR
from . import providers as P
from .mcp_server import server as mcp_server

ensure_home()
mcp_app = mcp_server.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True, host="0.0.0.0")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(title="Studio", lifespan=lifespan)


# ---------- auth: ägartoken i users.json (tom token = öppet, för lokal körning) ----------
def _tokens() -> dict[str, str]:
    return {u["token"]: name for name, u in users().items() if u.get("token")}


def auth(request: Request) -> str:
    toks = _tokens()
    if not toks:
        return "owner"
    t = request.headers.get("authorization", "").removeprefix("Bearer ").strip() or request.query_params.get("token", "") or request.cookies.get("studio_token", "")
    if t in toks:
        return toks[t]
    raise HTTPException(401, "token saknas eller fel")


class MCPAuth:
    """ASGI-skal som kräver samma token för /mcp."""
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "") in ("", "/mcp"):
            scope = dict(scope, path="/")  # /mcp utan avslutande snedstreck ska fungera utan redirect
        if scope["type"] == "http" and _tokens():
            hdrs = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            t = hdrs.get("authorization", "").removeprefix("Bearer ").strip()
            if t not in _tokens():
                from urllib.parse import parse_qs
                q = parse_qs(scope.get("query_string", b"").decode())
                if not (q.get("token") and q["token"][0] in _tokens()):
                    await JSONResponse({"error": "unauthorized"}, 401)(scope, receive, send)
                    return
        await self.inner(scope, receive, send)


app.mount("/mcp", MCPAuth(mcp_app))


@app.middleware("http")
async def _mcp_slash(request: Request, call_next):
    if request.scope.get("path") == "/mcp":
        request.scope["path"] = "/mcp/"
        request.scope["raw_path"] = b"/mcp/"
    return await call_next(request)


def err(e: Exception):
    code = 404 if isinstance(e, (FileNotFoundError, KeyError)) else 400
    raise HTTPException(code, str(e))


# ---------- grund ----------
@app.get("/api/me")
def me(user: str = Depends(auth)):
    return S.whoami(user)


@app.get("/api/settings")
def get_settings(user: str = Depends(auth)):
    return S.settings_public()


@app.put("/api/settings")
def put_settings(body: dict, user: str = Depends(auth)):
    s = load_settings()
    for k, v in body.items():
        if k in ("nycklar", "leverantorer", "home"):
            continue
        s[k] = v
    save_settings(s)
    return S.settings_public()


class KeyBody(BaseModel):
    namn: str
    varde: str


@app.put("/api/keys")
def put_key(b: KeyBody, user: str = Depends(auth)):
    if users().get(user, {}).get("role", "owner") != "owner":
        raise HTTPException(403, "bara ägaren ändrar nycklar")
    set_key(b.namn, b.varde)
    return keys_status()


@app.get("/api/credits")
def credits(user: str = Depends(auth)):
    return S.credits()


@app.get("/api/voices")
def voices(user: str = Depends(auth)):
    from .video.voices import list_voices
    return list_voices()


@app.get("/api/i18n/{lang}")
def i18n(lang: str):
    p = WEB_DIR / "i18n" / f"{lang}.json"
    if not p.exists():
        p = WEB_DIR / "i18n" / "sv.json"
    return json.loads(p.read_text())


# ---------- batcher ----------
@app.get("/api/batches")
def batches(lab: str = "video", sok: str = "", max_antal: int = 100, user: str = Depends(auth)):
    return W.list_batches(lab, sok, max_antal)


class NewBatch(BaseModel):
    tagg: str
    kod: str = ""
    lab: str = "video"
    brief: str = ""


@app.post("/api/batches")
def new_batch(b: NewBatch, user: str = Depends(auth)):
    try:
        return W.create_batch(b.kod, b.lab, b.brief) if b.kod else W.open_or_create(b.tagg, b.lab, b.brief)
    except Exception as e:
        err(e)


@app.get("/api/batches/{lab}/{kod}")
def batch(lab: str, kod: str, user: str = Depends(auth)):
    try:
        return W.batch_state(kod, lab)
    except Exception as e:
        err(e)


@app.delete("/api/batches/{lab}/{kod}")
def del_batch(lab: str, kod: str, user: str = Depends(auth)):
    try:
        return W.delete_batch(kod, lab)
    except Exception as e:
        err(e)


@app.get("/api/batches/{lab}/{kod}/file")
def get_file(lab: str, kod: str, fil: str, user: str = Depends(auth)):
    try:
        return {"fil": fil, "innehall": W.read_file(kod, fil, lab)}
    except Exception as e:
        err(e)


class FileBody(BaseModel):
    fil: str
    innehall: str


@app.put("/api/batches/{lab}/{kod}/file")
def put_file(lab: str, kod: str, b: FileBody, user: str = Depends(auth)):
    try:
        return W.write_file(kod, b.fil, b.innehall, lab)
    except Exception as e:
        err(e)


@app.post("/api/batches/{lab}/{kod}/upload")
async def upload(lab: str, kod: str, mapp: str = Form("raw"), files: list[UploadFile] = File(...), user: str = Depends(auth)):
    d = W.batch_dir(kod, lab)
    target = (d / mapp).resolve()
    if d.resolve() not in target.parents and target != d.resolve():
        raise HTTPException(400, "ogiltig mapp")
    target.mkdir(parents=True, exist_ok=True)
    out = []
    for f in files:
        name = Path(f.filename).name
        with (target / name).open("wb") as fh:
            while chunk := await f.read(1 << 20):
                fh.write(chunk)
        out.append(f"{mapp}/{name}")
    W.write_laget(kod, lab)
    return {"ok": True, "filer": out}


@app.get("/media/{lab}/{kod}/{path:path}")
def media(lab: str, kod: str, path: str, user: str = Depends(auth)):
    try:
        d = W.batch_dir(kod, lab)
    except Exception as e:
        err(e)
    p = (d / path).resolve()
    if d.resolve() not in p.parents or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, media_type=mimetypes.guess_type(p.name)[0] or "application/octet-stream",
                        headers={"Cache-Control": "no-cache"})   # filen kan ha gjorts om: webbläsaren frågar alltid om det finns en nyare


@app.get("/media-pub/{kod}/{path:path}")
def media_pub(kod: str, path: str, user: str = Depends(auth)):
    p = (HOME / "publicerat" / kod / path).resolve()
    if (HOME / "publicerat").resolve() not in p.parents or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p)


class NoteBody(BaseModel):
    fil: str
    text: str
    sekund: float = 0
    x: float | None = None
    y: float | None = None


@app.post("/api/batches/{lab}/{kod}/notes")
def add_note(lab: str, kod: str, b: NoteBody, user: str = Depends(auth)):
    try:
        return W.add_note(kod, b.fil, b.text, lab, b.sekund, b.x, b.y, av=user)
    except Exception as e:
        err(e)


class NotePatch(BaseModel):
    status: str = ""
    text: str = ""
    svar: str = ""
    rule: str | None = None


@app.patch("/api/batches/{lab}/{kod}/notes/{nid}")
def patch_note(lab: str, kod: str, nid: str, b: NotePatch, user: str = Depends(auth)):
    try:
        return W.update_note(kod, nid, lab, b.status, b.text, b.svar, av=user, rule=b.rule)
    except Exception as e:
        err(e)


class ApproveBody(BaseModel):
    fil: str
    godkand: bool = True


@app.post("/api/batches/{lab}/{kod}/approve")
def approve(lab: str, kod: str, b: ApproveBody, user: str = Depends(auth)):
    try:
        return W.approve(kod, b.fil, b.godkand, lab, av=user)
    except Exception as e:
        err(e)


@app.post("/api/batches/{lab}/{kod}/publish")
def publish(lab: str, kod: str, user: str = Depends(auth)):
    try:
        return PUB.queue(kod, lab, av=user)
    except Exception as e:
        err(e)


class ApplyBody(BaseModel):
    godkann_kostnad: bool = False


@app.post("/api/batches/{lab}/{kod}/publish/cancel")
def publish_cancel(lab: str, kod: str, user: str = Depends(auth)):
    try:
        W.set_publish_state(kod, lab, None)
    except Exception as e:
        err(e)
    return {"ok": True}


class NameBody(BaseModel):
    namn: str


@app.put("/api/batches/{lab}/{kod}/name")
def put_name(lab: str, kod: str, b: NameBody, user: str = Depends(auth)):
    try:
        W.write_file(kod, "namn.txt", b.namn.strip()[:120], lab)
    except Exception as e:
        err(e)
    return {"ok": True}


@app.post("/api/batches/{lab}/{kod}/apply-notes")
def apply_notes(lab: str, kod: str, b: ApplyBody, user: str = Depends(auth)):
    try:
        return S.gor_anteckningarna(kod, lab, b.godkann_kostnad, av=user)
    except Exception as e:
        err(e)


class ProdBody(BaseModel):
    steg: str
    argument: list[str] = []
    godkann_kostnad: bool = False


@app.post("/api/batches/{lab}/{kod}/produktion")
def produktion(lab: str, kod: str, b: ProdBody, user: str = Depends(auth)):
    try:
        return S.produktion(kod, b.steg, b.argument, lab, b.godkann_kostnad)
    except Exception as e:
        err(e)


@app.get("/api/steg")
def steg(user: str = Depends(auth)):
    return S.produktion("", "")


# ---------- jobb och uppgifter ----------
@app.get("/api/jobs")
def list_jobs(kod: str = "", user: str = Depends(auth)):
    return {"kors_nu": jobs.running(), "senaste": jobs.list_jobs(15, kod)}


@app.get("/api/jobs/{jid}")
def get_job(jid: str, rader: int = 60, user: str = Depends(auth)):
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404)
    return {**j, "logg": jobs.log_tail(jid, rader)}


@app.post("/api/jobs/{jid}/stop")
def stop_job(jid: str, user: str = Depends(auth)):
    return jobs.stop(jid)


class TaskBody(BaseModel):
    uppgift: str
    skill: str = ""
    kod: str = ""
    lab: str = "video"
    modell: str = "opus"
    godkann_kostnad: bool = False
    fortsatt: str = ""


@app.get("/api/tasks")
def list_tasks(user: str = Depends(auth)):
    return tasks.recent(15)


@app.post("/api/tasks")
def new_task(b: TaskBody, user: str = Depends(auth)):
    return tasks.run(b.uppgift, b.skill, b.kod, b.lab, b.modell, b.godkann_kostnad, b.fortsatt)


@app.get("/api/tasks/{tid}")
def get_task(tid: str, user: str = Depends(auth)):
    t = tasks.get(tid)
    if not t:
        raise HTTPException(404)
    return t


@app.post("/api/tasks/{tid}/stop")
def stop_task(tid: str, user: str = Depends(auth)):
    return tasks.stop(tid)


# ---------- kunskap ----------
@app.get("/api/knowledge")
def knowledge(tagg: str = "", user: str = Depends(auth)):
    m = K.map_of_knowledge(tagg)
    m.pop("husregler", None)
    return m


@app.get("/api/knowledge/rules/{vilken}")
def get_rule(vilken: str, user: str = Depends(auth)):
    return {"vilken": vilken, "text": K.rules(vilken)}


class TextBody(BaseModel):
    text: str


@app.put("/api/knowledge/rules/{vilken}")
def put_rule(vilken: str, b: TextBody, user: str = Depends(auth)):
    return {"fil": K.write_rule(vilken, b.text)}


@app.get("/api/knowledge/skills/{namn}")
def get_skill(namn: str, fil: str = "SKILL.md", user: str = Depends(auth)):
    return {"namn": namn, "fil": fil, "text": K.read_skill(namn, fil)}


@app.put("/api/knowledge/skills/{namn}")
def put_skill(namn: str, b: TextBody, fil: str = "SKILL.md", user: str = Depends(auth)):
    p = (HOME / "skills" / namn / fil).resolve()
    if (HOME / "skills").resolve() not in p.parents:
        raise HTTPException(400)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(b.text)
    return {"ok": True}


@app.get("/api/knowledge/products/{tagg}")
def get_product(tagg: str, user: str = Depends(auth)):
    return {"tagg": tagg, "text": K.read_product(tagg)}


class ProductBody(BaseModel):
    brand: str
    text: str


@app.put("/api/knowledge/products/{tagg}")
def put_product(tagg: str, b: ProductBody, user: str = Depends(auth)):
    p = HOME / "produkter" / f"{tagg}-{b.brand}.md"
    p.write_text(b.text)
    return {"ok": True, "fil": p.name}


@app.get("/api/knowledge/research/{tagg}")
def get_research(tagg: str, fil: str = "", user: str = Depends(auth)):
    return {"text": K.read_research(tagg, fil)} if fil else {"filer": K.list_research(tagg)}


class ResearchBody(BaseModel):
    fil: str
    text: str


@app.put("/api/knowledge/research/{tagg}")
def put_research(tagg: str, b: ResearchBody, user: str = Depends(auth)):
    p = (HOME / "research" / tagg / b.fil).resolve()
    if (HOME / "research").resolve() not in p.parents:
        raise HTTPException(400)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(b.text)
    return {"ok": True}


@app.get("/api/knowledge/search")
def search(ord: str, user: str = Depends(auth)):
    return K.search(ord)


@app.get("/api/knowledge/gold")
def gold(tagg: str = "", fil: str = "", user: str = Depends(auth)):
    r = K.gold(tagg, fil)
    return {"text": r} if isinstance(r, str) else {"filer": r}


# ---------- webben ----------
# ---------- brands, kort (characters/rooms/personas/catalog) och swaps-bibliotek ----------
@app.get("/api/brands")
def brands(user: str = Depends(auth)):
    return BR.list_brands()


@app.get("/api/shops")
def shops(user: str = Depends(auth)):
    return BR.list_shops()


class ShopBody(BaseModel):
    namn: str


@app.post("/api/shops")
def new_shop(b: ShopBody, user: str = Depends(auth)):
    try:
        return BR.create_shop(b.namn)
    except Exception as e:
        err(e)


class ShopProductBody(BaseModel):
    tagg: str
    produkt: str = ""


@app.post("/api/shops/{shop}/products")
def new_shop_product(shop: str, b: ShopProductBody, user: str = Depends(auth)):
    try:
        return BR.add_product(shop, b.tagg, b.produkt)
    except Exception as e:
        err(e)


@app.get("/api/brands/{tagg}/{kind}")
def brand_cards(tagg: str, kind: str, user: str = Depends(auth)):
    try:
        return BR.read_cards(tagg, kind)
    except Exception as e:
        err(e)


class CardsBody(BaseModel):
    kort: list[dict]


@app.put("/api/brands/{tagg}/{kind}")
def put_brand_cards(tagg: str, kind: str, b: CardsBody, user: str = Depends(auth)):
    try:
        return BR.write_cards(tagg, kind, b.kort)
    except Exception as e:
        err(e)


@app.post("/api/brands/{tagg}/{kind}/upload")
async def brand_upload(tagg: str, kind: str, files: list[UploadFile] = File(...), user: str = Depends(auth)):
    try:
        d = BR.image_dir(tagg, kind)
    except Exception as e:
        err(e)
    out = []
    for f in files:
        name = Path(f.filename).name.replace(" ", "_")
        with (d / name).open("wb") as fh:
            while chunk := await f.read(1 << 20):
                fh.write(chunk)
        out.append(name)
    return {"ok": True, "filer": out}


@app.get("/media-brand/{tagg}/{kind}/{fil}")
def media_brand(tagg: str, kind: str, fil: str, user: str = Depends(auth)):
    try:
        p = (BR.image_dir(tagg, kind) / fil).resolve()
    except Exception as e:
        err(e)
    if not p.is_file() or p.parent != BR.image_dir(tagg, kind).resolve():
        raise HTTPException(404)
    return FileResponse(p)


@app.get("/api/swaps")
def swaps(tagg: str = "", user: str = Depends(auth)):
    return BR.swaps(tagg)


# ---------- Create / Swap video (Kie: Nano Banana + Seedance), Review ----------
from .video import swap as SW, multi as MU
from . import brandgen as BG, gen as GEN


@app.get("/api/gen/models")
def gen_models(user: str = Depends(auth)):
    return GEN.catalog()


@app.get("/api/gen/estimate")
def gen_estimate(modell: str = "bytedance/seedance-2-mini", sekunder: int = 4, upplosning: str = "720p", user: str = Depends(auth)):
    return SW.estimate(modell, sekunder, upplosning)


@app.get("/api/swaps/list")
def swaps_list(tagg: str = "", kod: str = "", user: str = Depends(auth)):
    return SW.list_swaps(tagg, kod)


async def _klipp_in(tagg: str, kod: str, lank: str, onskan: str, namn: str, file: UploadFile | None) -> tuple[str, str]:
    """Källan till en swap: (batchkod, sökväg eller länk). Skapar batch om kod saknas, sparar uppladdad fil i reference/."""
    if not (lank or file):
        raise ValueError("ladda upp en fil eller ge en länk")
    if lank and not lank.startswith(("http://", "https://", "library:")):
        raise ValueError("länken måste börja med http eller library:")
    if not kod:
        if not tagg:
            raise ValueError("tagg eller kod krävs")
        kod = W.create_batch(W.next_batch_kod(tagg), "video", f"# Create / Swap\n\n{onskan}\n")["kod"]
        (W.batch_dir(kod, "video") / "namn.txt").write_text(("Swap: " + (namn or onskan or lank))[:80])
    if file is None:
        return kod, lank
    d = W.batch_dir(kod, "video") / "reference"
    d.mkdir(exist_ok=True)
    src = d / Path(file.filename).name.replace(" ", "_")
    with open(src, "wb") as fh:
        while chunk := await file.read(1 << 20):
            fh.write(chunk)
    return kod, str(src)


@app.post("/api/swaps/new")
async def swaps_new(tagg: str = Form(""), kod: str = Form(""), lank: str = Form(""), onskan: str = Form(""), start: float = Form(0), slut: float = Form(0),
                    val: str = Form("{}"), modell: str = Form("bytedance/seedance-2-mini"), sekunder: int = Form(4), upplosning: str = Form("720p"),
                    namn: str = Form(""), file: UploadFile | None = File(None), user: str = Depends(auth)):
    """Steg 1: klippet. Antingen file (uppladdad), lank (TikTok/Instagram/YouTube/direkt) eller lank='library:<KOD>/Exports/<fil>'. Skapar batch om kod saknas."""
    try:
        kod, src = await _klipp_in(tagg, kod, lank, onskan, namn, file)
        s = SW.new_swap(kod, src, onskan, start, slut or None, json.loads(val or "{}"), modell, sekunder, upplosning, namn)
        return s
    except Exception as e:
        err(e)


@app.get("/api/swaps/{kod}/{sid}")
def swap_get(kod: str, sid: str, user: str = Depends(auth)):
    try:
        s = SW.load(kod, sid)
        s["jobb"] = jobs.running_for(kod)
        return s
    except Exception as e:
        err(e)


class SwapPatch(BaseModel):
    onskan: str | None = None
    val: dict | None = None
    modell: str | None = None
    sekunder: int | None = None
    upplosning: str | None = None
    namn: str | None = None
    plan: dict | None = None


@app.put("/api/swaps/{kod}/{sid}")
def swap_put(kod: str, sid: str, b: SwapPatch, user: str = Depends(auth)):
    try:
        return SW.update(kod, sid, **b.model_dump())
    except Exception as e:
        err(e)


@app.post("/api/swaps/{kod}/{sid}/tolka")
def swap_tolka(kod: str, sid: str, user: str = Depends(auth)):
    """Steg 2: Gemini ser klippet, textmodellen skriver planen (kostar under 1 credit). Körs som jobb."""
    if jobs.running_for(kod):
        return {"status": "upptagen", "jobb": jobs.running_for(kod)}
    j = jobs.start_module(f"tolka swap {sid}", "studio.video.swap", [kod, sid, "tolka"], kod=kod, lab="video", kostnad="Gemini ca 0,5 credit", steg="swap_tolka",
                          cwd=Path(__file__).resolve().parent.parent)
    return {"status": "startad", "jobb_id": j["id"]}


class RunBody(BaseModel):
    godkann_kostnad: bool = False


@app.post("/api/swaps/{kod}/{sid}/kor")
def swap_run(kod: str, sid: str, b: RunBody, user: str = Depends(auth)):
    """Steg 3–5: startbild, video, QA. Kostar credits: kräver godkann_kostnad=true (knappen Kör i appen)."""
    try:
        s = SW.load(kod, sid)
    except Exception as e:
        err(e)
    if not b.godkann_kostnad:
        return {"status": "kräver godkännande", "kostnad": SW.estimate_for(s)}
    if jobs.running_for(kod):
        return {"status": "upptagen", "jobb": jobs.running_for(kod)}
    j = jobs.start_module(f"swap {sid}", "studio.video.swap", [kod, sid, "kor"], kod=kod, lab="video", kostnad=f"ca {s['kostnad']['uppskattad']} credits", steg="swap",
                          cwd=Path(__file__).resolve().parent.parent)
    return {"status": "startad", "jobb_id": j["id"]}


class StillBody(BaseModel):
    zoom: float = 0.03


@app.post("/api/swaps/{kod}/{sid}/stillbild")
def swap_stillbild(kod: str, sid: str, b: StillBody, user: str = Depends(auth)):
    """Gratis: använd startbilden med mjuk zoom i stället för AI-video. Är det en scen i en hel video sätts den ihop igen."""
    try:
        if jobs.running_for(kod):
            raise ValueError("ett jobb körs, vänta tills det är klart")
        s = SW.stillbild(kod, sid, b.zoom, log=lambda *_: None)
        j = MU.starta(kod, s["flera"]["id"], "satt") if s.get("flera") else None
        return {"status": "klar", "jobb_id": j["id"] if j else ""}
    except Exception as e:
        err(e)


class StatusBody(BaseModel):
    status: str


@app.post("/api/swaps/{kod}/{sid}/status")
def swap_status(kod: str, sid: str, b: StatusBody, user: str = Depends(auth)):
    try:
        return SW.set_status(kod, sid, b.status, av=user)
    except Exception as e:
        err(e)


@app.delete("/api/swaps/{kod}/{sid}")
def swap_delete(kod: str, sid: str, user: str = Depends(auth)):
    try:
        return SW.delete(kod, sid)
    except Exception as e:
        err(e)


# ---------- Flera delar: byt flera scener i en hel video ----------
@app.get("/api/flera/list")
def flera_list(tagg: str = "", kod: str = "", user: str = Depends(auth)):
    return MU.lista(tagg, kod)


@app.post("/api/flera/new")
async def flera_new(tagg: str = Form(""), kod: str = Form(""), lank: str = Form(""), onskan: str = Form(""), val: str = Form("{}"),
                    modell: str = Form("bytedance/seedance-2-mini"), namn: str = Form(""), file: UploadFile | None = File(None), user: str = Depends(auth)):
    """Steg 1: hämta hela videon och hitta scenerna. Gratis."""
    from starlette.concurrency import run_in_threadpool
    try:
        kod, src = await _klipp_in(tagg, kod, lank, onskan, namn, file)
        return await run_in_threadpool(MU.new, kod, src, onskan, json.loads(val or "{}"), modell, "720p", namn)
    except Exception as e:
        err(e)


@app.get("/api/flera/{kod}/{mid}")
def flera_get(kod: str, mid: str, user: str = Depends(auth)):
    try:
        return {**MU.load(kod, mid), "jobb": jobs.running_for(kod)}
    except Exception as e:
        err(e)


class FleraBody(BaseModel):
    scener: list[int] = []
    onskan: str | None = None
    val: dict | None = None
    modell: str | None = None
    onskan_per_scen: dict[int, str] | None = None
    vid: float | None = None
    nr: int | None = None
    godkann_kostnad: bool = False
    status: str = ""


@app.post("/api/flera/{kod}/{mid}/{steg}")
def flera_steg(kod: str, mid: str, steg: str, b: FleraBody, user: str = Depends(auth)):
    """dela (vid) · ihop (nr) · valj (scener) · tolka · kor (kräver godkann_kostnad) · satt · status"""
    try:
        m = MU.load(kod, mid)
        j = jobs.running_for(kod)
        if j:
            return {"status": "upptagen", "jobb": j}
        if steg == "dela":
            return MU.dela(kod, mid, b.vid or 0)
        if steg == "ihop":
            return MU.sla_ihop(kod, mid, -1 if b.nr is None else b.nr)
        if steg == "valj":
            return MU.valj(kod, mid, b.scener, b.onskan, b.val, b.modell, b.onskan_per_scen)
        if steg == "status":
            return MU.set_status(kod, mid, b.status, user)
        if steg == "kor" and not b.godkann_kostnad:
            return {"status": "kräver godkännande", "kostnad": m["kostnad"]}
        if steg not in ("tolka", "kor", "satt"):
            raise ValueError("okänt steg")
        return {"status": "startad", "jobb_id": MU.starta(kod, mid, steg)["id"]}
    except Exception as e:
        err(e)


@app.delete("/api/flera/{kod}/{mid}")
def flera_delete(kod: str, mid: str, user: str = Depends(auth)):
    try:
        if jobs.running_for(kod):
            raise ValueError("ett jobb körs, vänta tills det är klart")
        return MU.delete(kod, mid)
    except Exception as e:
        err(e)


@app.get("/api/review")
def review(tagg: str = "", user: str = Depends(auth)):
    """Allt som genererats och väntar på ett ja: swappar, karaktärer, rum, produktark."""
    items = [{"typ": "swap", **s} for s in SW.list_swaps(tagg) if s["status"] in ("att_granska", "godkand", "avbojd") and not s.get("flera")]
    items += [{"typ": "flera", **m} for m in MU.lista(tagg) if m["har_resultat"] and m["status"] in ("att_granska", "godkand", "avbojd")]
    for b in BR.list_brands():
        if tagg and b["tagg"] != tagg:
            continue
        for kind in ("characters", "rooms", "catalog"):
            for c in BR.read_cards(b["tagg"], kind):
                st = c.get("falt", {}).get("status", "")
                ark = c.get("falt", {}).get("produktark", "")
                if st in ("utkast", "fel") or ark == "utkast":
                    items.append({"typ": kind, "tagg": b["tagg"], "id": c["id"], "namn": c["namn"], "status": "att_granska" if st != "fel" else "fel",
                                  "bild": c["bilder"][0] if c.get("bilder") else "", "fel": c.get("falt", {}).get("fel", "")})
    return items


# ---------- generering för kort: karaktärer, röster, rum, katalog ----------
class GenCardBody(BaseModel):
    id: str = ""
    namn: str = ""
    beskrivning: str = ""
    falt: dict = {}
    godkann_kostnad: bool = False
    extra: str = ""
    url: str = ""
    kod: str = ""
    fil: str = ""
    sekund: float = 0


def _bg_job(tagg: str, what: str, cid: str, extra: list[str], kostnad: str) -> dict:
    j = jobs.start_module(f"{what} {cid}", "studio.brandgen", [tagg, what, cid, *extra], kod="", lab="", kostnad=kostnad, steg=what,
                          cwd=Path(__file__).resolve().parent.parent)
    return {"status": "startad", "jobb_id": j["id"], "id": cid}


@app.post("/api/brands/{tagg}/characters/generate")
def gen_character(tagg: str, b: GenCardBody, user: str = Depends(auth)):
    """Nytt kort (eller befintligt id) -> karaktärsark + ansikte med Nano Banana 3 (ca 10 credits ≈ 0,05 USD)."""
    est = GEN.estimate_image("nano-banana-3", "2K")["credits"] + GEN.estimate_image("nano-banana-3", "1K")["credits"]
    if not b.godkann_kostnad:
        return {"status": "kräver godkännande", "credits": est, "usd": round(est * GEN.USD_PER_CREDIT, 2)}
    try:
        c = BG._get_card(tagg, "characters", b.id) if b.id else BG.new_card(tagg, "characters", b.namn, b.beskrivning, b.falt)
        if b.beskrivning and b.id:
            BG._set(tagg, "characters", b.id, beskrivning=b.beskrivning)
        BG._set(tagg, "characters", c["id"], falt={"status": "genereras"})
        return _bg_job(tagg, "karaktar", c["id"], [], f"ca {est:g} credits")
    except Exception as e:
        err(e)


@app.post("/api/brands/{tagg}/characters/{cid}/voices")
def gen_voices(tagg: str, cid: str, b: GenCardBody, user: str = Depends(auth)):
    """Tre röstförslag från ElevenLabs röstdesign (drar några hundra tecken)."""
    try:
        BG._get_card(tagg, "characters", cid)
        return _bg_job(tagg, "rost", cid, [b.extra] if b.extra else [], "ElevenLabs röstdesign, några hundra tecken")
    except Exception as e:
        err(e)


@app.get("/api/brands/{tagg}/characters/{cid}/voices")
def get_voices(tagg: str, cid: str, user: str = Depends(auth)):
    p = BR.image_dir(tagg, "characters") / "voices" / f"{cid}.json"
    return json.loads(p.read_text()) if p.exists() else {"forslag": []}


class VoicePick(BaseModel):
    generated_voice_id: str


@app.post("/api/brands/{tagg}/characters/{cid}/voice-pick")
def pick_voice(tagg: str, cid: str, b: VoicePick, user: str = Depends(auth)):
    try:
        return BG.voice_pick(tagg, cid, b.generated_voice_id)
    except Exception as e:
        err(e)


@app.get("/media-brand/{tagg}/characters/voices/{fil}")
def media_voice(tagg: str, fil: str, user: str = Depends(auth)):
    p = (BR.image_dir(tagg, "characters") / "voices" / fil).resolve()
    if not p.is_file() or p.parent != (BR.image_dir(tagg, "characters") / "voices").resolve():
        raise HTTPException(404)
    return FileResponse(p)


@app.post("/api/brands/{tagg}/rooms/frame")
def room_frame(tagg: str, b: GenCardBody, user: str = Depends(auth)):
    """Bildruta ur en video i en batch blir ett rum (gratis). kod + fil (t.ex. Exports/x.mp4 eller raw/x.mp4) + sekund."""
    try:
        return BG.room_from_frame(tagg, b.kod, b.fil, b.sekund, b.namn)
    except Exception as e:
        err(e)


@app.post("/api/brands/{tagg}/rooms/generate")
def room_generate(tagg: str, b: GenCardBody, user: str = Depends(auth)):
    est = GEN.estimate_image("nano-banana-3", "2K")["credits"]
    if not b.godkann_kostnad:
        return {"status": "kräver godkännande", "credits": est, "usd": round(est * GEN.USD_PER_CREDIT, 2)}
    try:
        c = BG._get_card(tagg, "rooms", b.id) if b.id else BG.new_card(tagg, "rooms", b.namn, b.beskrivning, b.falt)
        BG._set(tagg, "rooms", c["id"], falt={"status": "genereras"})
        return _bg_job(tagg, "rum", c["id"], [], f"ca {est:g} credits")
    except Exception as e:
        err(e)


@app.post("/api/brands/{tagg}/catalog/import")
def catalog_import(tagg: str, b: GenCardBody, user: str = Depends(auth)):
    """Importera en produkt från en produktsida (gratis): bilder, namn, pris, text. Skriver produktprofil om ingen finns."""
    if not b.url.startswith("http"):
        raise HTTPException(400, "url krävs")
    try:
        c = BG._get_card(tagg, "catalog", b.id) if b.id else BG.new_card(tagg, "catalog", b.namn, "", {"länk": b.url}, status="genereras")
        return _bg_job(tagg, "importera", c["id"], [b.url], "gratis")
    except Exception as e:
        err(e)


@app.post("/api/brands/{tagg}/catalog/{cid}/sheet")
def catalog_sheet(tagg: str, cid: str, b: GenCardBody, user: str = Depends(auth)):
    est = GEN.estimate_image("nano-banana-3", "2K")["credits"]
    if not b.godkann_kostnad:
        return {"status": "kräver godkännande", "credits": est, "usd": round(est * GEN.USD_PER_CREDIT, 2)}
    try:
        BG._get_card(tagg, "catalog", cid)
        return _bg_job(tagg, "produktark", cid, [], f"ca {est:g} credits")
    except Exception as e:
        err(e)


class CardStatus(BaseModel):
    status: str
    falt: str = "status"


@app.post("/api/brands/{tagg}/{kind}/{cid}/status")
def card_status(tagg: str, kind: str, cid: str, b: CardStatus, user: str = Depends(auth)):
    try:
        return BG._set(tagg, kind, cid, falt={b.falt: b.status})
    except Exception as e:
        err(e)


@app.get("/api/costs")
def costs(user: str = Depends(auth)):
    """Verklig kostnad per körning (kostnader.jsonl), senaste 200."""
    p = HOME / "kostnader.jsonl"
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
    return {"rader": rows[-200:], "summa_credits": round(sum(r.get("credits", 0) for r in rows), 1)}


def _web_version() -> str:
    """Versionsstämpel från filernas ändringstid, så webbläsaren aldrig kör gammal JS/CSS."""
    return str(int(max(f.stat().st_mtime for f in WEB_DIR.rglob("*") if f.is_file())))


@app.get("/", response_class=HTMLResponse)
def index():
    html = (WEB_DIR / "index.html").read_text()
    v = _web_version()
    html = html.replace("/static/style.css", f"/static/style.css?v={v}").replace("/static/app.js", f"/static/app.js?v={v}").replace("/static/create.js", f"/static/create.js?v={v}")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


class _NoCacheStatic(StaticFiles):
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r


app.mount("/static", _NoCacheStatic(directory=str(WEB_DIR)), name="static")
