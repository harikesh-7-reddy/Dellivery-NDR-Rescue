"""Single-process persistent FastAPI service. Keep one process per database."""

import os, json, time, threading, re, hmac, uuid, secrets
from contextlib import asynccontextmanager
from pathlib import Path
from collections import deque
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
import requests
import engine as core
from engine import db, store, save as save, load, tick, start, process
from policy import LANGS, ACTIONS
from storage import digest

DB = core.DB
ADMIN = os.getenv("ADMIN_TOKEN", "")
EVAL = os.getenv("ENABLE_EVAL", "false").lower() == "true"
PUBLIC = os.getenv("PUBLIC_MODE", "false").lower() == "true"
KEY = core.KEY
STATIC = Path(__file__).with_name("static")
_attempts = {}


@asynccontextmanager
async def lifespan(app):
    core.DB, core.KEY = DB, KEY
    store()
    core.STOP.clear()
    workers = [(tick, 10), (core.retry, 10)]
    if KEY:
        workers.append((core.poll_once, max(30, int(os.getenv("POLL_SECONDS", "180")))))
    threads = [
        threading.Thread(target=core.worker, args=task, daemon=True) for task in workers
    ]
    for t in threads:
        t.start()
    yield
    core.STOP.set()
    for t in threads:
        t.join(timeout=0.5)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(RequestValidationError)
async def validation(r, exc):
    return JSONResponse({"detail": "Invalid JSON request"}, 422)


@app.middleware("http")
async def protections(r, call_next):
    core.DB, core.KEY = DB, KEY
    if r.method == "POST":
        length = r.headers.get("content-length", "")
        if not length.isdigit() or len(length) > 8 or int(length) > 20000:
            return JSONResponse({"detail": "Body too large or missing length"}, 413)
        if r.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "JSON required"}, 415)
        origin = r.headers.get("origin")
        if origin and origin not in {
            "https://" + r.headers["host"],
            "http://" + r.headers["host"],
        }:
            return JSONResponse({"detail": "Cross-origin request denied"}, 403)
        if r.url.path in ("/api/login", "/api/eval/conversations"):
            now = time.monotonic()
            ident = (
                r.headers.get("fly-client-ip")
                if os.getenv("FLY_APP_NAME")
                else r.client.host
                if r.client
                else "local"
            )
            key = (ident, r.url.path)
            if len(_attempts) > 5000:
                for k in list(_attempts):
                    if not _attempts[k] or _attempts[k][-1] < now - 60:
                        _attempts.pop(k)
            recent = _attempts.setdefault(key, deque())
            while recent and recent[0] < now - 60:
                recent.popleft()
            if len(recent) >= (10 if key[1] == "/api/login" else 90):
                return JSONResponse({"detail": "Try again later"}, 429)
            recent.append(now)
    try:
        response = await call_next(r)
    except Exception:
        return JSONResponse({"detail": "Operation unavailable"}, 500)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        }
    )
    return response


def signature(scope):
    return hmac.new(ADMIN.encode(), scope.encode(), "sha256").hexdigest()


def admin(r):
    if ADMIN:
        if hmac.compare_digest(
            r.headers.get("Authorization", "").encode(), ("Bearer " + ADMIN).encode()
        ):
            return
        raw = r.cookies.get("ndr", "")
        if re.fullmatch(r"[A-Za-z0-9_-]{43}", raw):
            with db() as c:
                if c.execute(
                    "SELECT 1 FROM sessions WHERE token_hash=? AND expires>?",
                    (signature(raw), time.time()),
                ).fetchone():
                    return
        expiry, _, mac = raw.partition(".")
        if (
            re.fullmatch("[0-9]{10}", expiry)
            and int(expiry) > time.time()
            and hmac.compare_digest(mac.encode(), signature("login:" + expiry).encode())
        ):
            # Honour existing signed v1 sessions only until they expire or log out.
            with db() as c:
                if not c.execute(
                    "SELECT 1 FROM sessions WHERE token_hash=?",
                    (signature("revoked:" + raw),),
                ).fetchone():
                    return
    raise HTTPException(401, "Operator token required")


def ev(r):
    if not EVAL:
        raise HTTPException(404)
    if not PUBLIC:
        admin(r)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    with db() as c:
        c.execute("SELECT 1")
    return {"ok": True, "public_eval": bool(PUBLIC and EVAL), "release": "inbox-v2.1"}


@app.post("/api/login")
def login(d: dict):
    token = d.get("token")
    if (
        not ADMIN
        or not isinstance(token, str)
        or not hmac.compare_digest(token.encode(), ADMIN.encode())
    ):
        raise HTTPException(401, "Invalid operator token")
    session = secrets.token_urlsafe(32)
    with db() as c:
        c.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
        c.execute(
            "INSERT INTO sessions VALUES(?,?)",
            (signature(session), int(time.time()) + 28800),
        )
    response = JSONResponse({"ok": True})
    response.set_cookie(
        "ndr",
        session,
        max_age=28800,
        httponly=True,
        secure=os.getenv("SECURE_COOKIES", "false") == "true",
        samesite="strict",
    )
    return response


@app.post("/api/logout")
def logout(r: Request):
    raw = r.cookies.get("ndr", "")
    if raw:
        with db() as c:
            c.execute("DELETE FROM sessions WHERE token_hash=?", (signature(raw),))
            if re.fullmatch(r"[0-9]{10}\.[a-f0-9]{64}", raw):
                c.execute(
                    "INSERT OR IGNORE INTO sessions VALUES(?,?)",
                    (signature("revoked:" + raw), int(raw[:10])),
                )
    response = JSONResponse({"ok": True})
    response.delete_cookie("ndr")
    return response


def request_id(r, d):
    value = r.headers.get("Idempotency-Key", d.get("message_id"))
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value):
        raise HTTPException(422, "Invalid idempotency key")
    return value


def capability(i, scope):
    return i + "." + store().mac(scope + ":" + i)


def verify(token, scope):
    i = token.split(".")[0]
    if not re.fullmatch(r"[a-f0-9]{32}", i) or not hmac.compare_digest(
        token.encode(), capability(i, scope).encode()
    ):
        raise HTTPException(403, "Invalid conversation access")
    return i


@app.post("/api/eval/conversations")
def evstart(r: Request, d: dict):
    ev(r)
    key, awb = d.get("tms_api_key"), d.get("awb")
    if (
        not isinstance(key, str)
        or not re.fullmatch("[!-~]{1,512}", key)
        or key == "demo"
        or not isinstance(awb, str)
        or not re.fullmatch("[A-Za-z0-9_-]{1,64}", awb)
    ):
        raise HTTPException(422, "Invalid AWB or key")
    try:
        e = next(
            (
                x
                for x in core.client(key).events(awb)
                if isinstance(x, dict) and x.get("awb") == awb
            ),
            None,
        )
    except requests.HTTPError as err:
        if err.response is not None and err.response.status_code in (401, 403):
            raise HTTPException(401, "TMS credentials rejected") from None
        raise HTTPException(503, "Carrier unavailable") from None
    except (requests.RequestException, RuntimeError):
        raise HTTPException(503, "Carrier unavailable") from None
    if not e:
        raise HTTPException(404, "No open NDR")
    try:
        s, m = start(e, key, "eval")
    except ValueError:
        raise HTTPException(502, "Invalid carrier record") from None
    messages = (
        []
        if s["status"] == "opt_out"
        else [{"text": x["text"]} for x in m if x["role"] == "agent"][:1]
    )
    return dict(conversation_id=capability(s["id"], "eval"), messages=messages)


@app.post("/api/eval/conversations/{id}/messages")
def evmsg(id: str, r: Request, d: dict):
    ev(r)
    i = verify(id, "eval")
    if load(i)[0]["demo"]:
        raise HTTPException(403)
    return process(i, d.get("text"), request_id(r, d))


def owned(i):
    s, m = load(i)
    if not (s["demo"] or (KEY and s["tenant"] == digest(KEY))):
        raise HTTPException(403, "Wrong workspace")
    return s, m


def detail(s, m):
    fields = (
        "id",
        "ndr",
        "awb",
        "language",
        "status",
        "brand",
        "reason",
        "created",
        "demo",
        "timeline",
        "outcome",
        "sync_error",
        "confirmed",
        "attempted_at",
        "customer_name",
        "city",
        "payment_mode",
        "attempt_no",
        "cod_amount",
        "contacted_at",
        "resolved_at",
        "last_customer",
        "reminded",
        "source",
        "voice",
    )
    return dict(s={k: s[k] for k in fields if k in s}, m=m)


def brand_name(value):
    if not isinstance(value, str) or not 0 < len(value.strip()) <= 80:
        raise HTTPException(422, "Invalid brand")
    return value.strip()


@app.post("/api/demo")
def demo(r: Request, d: dict):
    admin(r)
    reason = d.get("reason", "CUSTOMER_NOT_REACHABLE")
    if (
        reason
        not in (
            "CUSTOMER_NOT_REACHABLE",
            "FUTURE_DELIVERY_REQUESTED",
            "ADDRESS_ISSUE",
            "COD_NOT_READY",
            "CUSTOMER_REFUSED",
            "NOT_ORDERED",
            "REFUSED",
        )
        or d.get("language", "en") not in LANGS
    ):
        raise HTTPException(422, "Invalid reason or language")
    name = d.get("customer_name", "")
    if not isinstance(name, str) or len(name) > 80:
        raise HTTPException(422, "Invalid demo name")
    rid = request_id(r, d)
    uid = store().mac("demo:" + rid)[:20] if rid else uuid.uuid4().hex[:20]
    s, m = start(
        dict(
            awb="DEMO-" + uid,
            customer={"name": name.strip() or "Demo customer"},
            payment_mode="COD",
            attempt_no=1,
            fingerprint=store().mac(json.dumps(d, sort_keys=True)),
            reason_code=reason,
            language=d.get("language", "en"),
            brand=brand_name(d.get("brand", "Demo")),
            address={"city": "Hyderabad"},
        ),
        "demo",
    )
    return detail(s, m)


def summaries():
    with db() as c:
        data = c.execute(
            "SELECT summary FROM cases WHERE tenant IN (?,?) ORDER BY touched DESC",
            (digest("demo"), digest(KEY) if KEY else ""),
        ).fetchall()
    return [json.loads(row[0]) for row in data]


def show_name(x):
    box = x.pop("name_box", None)
    x["customer_name"] = store().dec(box) if box else None
    return x


@app.get("/api/list")
def listing(r: Request, page: int = 1):
    admin(r)
    if page < 1:
        raise HTTPException(422)
    return [detail(*owned(x["id"])) for x in summaries()[(page - 1) * 50 : page * 50]]


@app.get("/api/overview")
def overview(
    r: Request,
    workspace: str = "all",
    status: str = "",
    search: str = "",
    page: int = 1,
):
    admin(r)
    if page < 1 or workspace not in ("all", "demo", "sandbox"):
        raise HTTPException(422)
    items = [
        x
        for x in summaries()
        if workspace == "all" or x["demo"] == (workspace == "demo")
    ]
    results = []
    needle = search.strip().casefold()
    for x in items:
        if status and x["status"] != status:
            continue
        if (
            needle
            and needle
            not in " ".join([x["awb"], x["brand"], x["reason"], x["ndr"]]).casefold()
        ):
            if needle not in (show_name(x)["customer_name"] or "").casefold():
                continue
        results.append(x)
    chunk = results[(page - 1) * 40 : page * 40]
    for x in chunk:
        if "customer_name" not in x:
            show_name(x)

    with db() as c:
        poll = c.execute("SELECT value FROM metadata WHERE name='poll'").fetchone()
    return dict(
        metrics=core.metrics(items),
        items=chunk,
        total=len(results),
        polling=bool(KEY),
        poll=json.loads(poll[0]) if poll else None,
        brands=sorted({x["brand"] for x in items}),
    )


@app.post("/api/inbox")
def inbox(r: Request, d: dict):
    admin(r)
    if (
        not all(
            isinstance(d.get(k, ""), str) and len(d.get(k, "")) <= 150
            for k in ("workspace", "status", "search")
        )
        or type(d.get("page", 1)) is not int
    ):
        raise HTTPException(422, "Invalid filters")
    return overview(
        r,
        d.get("workspace", "demo"),
        d.get("status", ""),
        d.get("search", ""),
        d.get("page", 1),
    )


@app.get("/api/cases/{i}")
def case(i: str, r: Request):
    admin(r)
    return detail(*owned(i))


@app.post("/api/chat/{i}")
def chat(i: str, r: Request, d: dict):
    admin(r)
    owned(i)
    return process(i, d.get("text"), request_id(r, d))


@app.post("/api/takeover/{i}")
def takeover(i: str, r: Request, d: dict):
    admin(r)
    owned(i)
    return core.takeover(i, d, request_id(r, d))


@app.get("/api/brand")
def brand(r: Request, name: str):
    admin(r)
    return core.config(brand_name(name))


@app.post("/api/brand")
def set_brand(r: Request, d: dict):
    admin(r)
    name = brand_name(d.get("name"))
    cfg = {k: d.get(k) for k in ("tone", "languages", "actions")}
    if cfg["tone"] not in ("friendly", "direct"):
        raise HTTPException(422, "Invalid tone")
    for k, options in (("languages", LANGS), ("actions", ACTIONS)):
        v = cfg[k]
        if (
            not isinstance(v, list)
            or (k == "languages" and not v)
            or not all(t in options for t in v)
        ):
            raise HTTPException(422, "Invalid policy")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO brands VALUES(?,?)", (name, json.dumps(cfg)))
    return cfg


@app.post("/api/link/{i}")
def customer_link(i: str, r: Request):
    admin(r)
    owned(i)
    return {"fragment": "#chat=" + capability(i, "chat")}


@app.get("/api/customer")
@app.post("/api/customer")
def customer(r: Request, d: dict | None = None):
    i = verify(r.headers.get("X-Chat-Token", ""), "chat")
    if r.method == "POST":
        process(i, (d or {}).get("text"), request_id(r, d or {}))
    s, m = load(i)
    return {
        "messages": m,
        "status": s["status"],
        "demo": s["demo"],
        "brand": s["brand"],
    }


def run():
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("BIND", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        access_log=False,
    )


if __name__ == "__main__":
    run()
