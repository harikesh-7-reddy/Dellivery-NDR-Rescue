"""Delivery side effects. Locks are per customer. HTTP runs outside all SQLite transactions."""

import os, time, json, threading, uuid, re, statistics, logging
from datetime import datetime
from fastapi import HTTPException
import requests
from agent import TEXT, initial, step, valid_date, IST
from policy import DEFAULT, wants_stop, COMMERCIAL
from storage import database, digest, phone_key
from tms import TMS
import voice

log = logging.getLogger("ndr")
DB = os.getenv("DB_PATH", "rescue.db")
KEY = os.getenv("TMS_API_KEY", "")
STOP = threading.Event()
_stripes = [threading.RLock() for _ in range(521)]


def lock(customer):
    return _stripes[hash(customer) % len(_stripes)]


def store():
    return database(DB)


def db():
    return store().db()


def save(s, m):
    store().save(s, m)


def load(i):
    record = store().load(i)
    if not record:
        raise HTTPException(404, "Unknown conversation")
    return record


def client(key):
    return TMS(key, store().reserve)


def record(s, event):
    s["timeline"].append(dict(action=event, at=time.time()))


def add(m, role, text):
    if text:
        m.append(dict(role=role, text=text, at=time.time()))


def config(brand):
    with db() as c:
        r = c.execute("SELECT config FROM brands WHERE name=?", (brand,)).fetchone()
    return json.loads(r[0]) if r else DEFAULT


def credential(s):
    if s["demo"]:
        return "demo"
    if KEY and s["tenant"] == digest(KEY):
        return KEY
    with db() as c:
        r = c.execute(
            "SELECT ciphertext FROM credentials WHERE tenant=?", (s["tenant"],)
        ).fetchone()
    if not r:
        raise HTTPException(503, "Restore tenant credentials")
    return store().dec(r[0])


def start(e, key, source="poll"):
    if not isinstance(e, dict):
        raise ValueError("Malformed event")
    awb = e.get("awb")
    ndr = e.get("ndr_id", awb if key == "demo" else None)
    customer_data = e.get("customer", {})
    if not (
        isinstance(awb, str)
        and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", awb)
        and isinstance(ndr, str)
        and 0 < len(ndr) <= 128
        and isinstance(e.get("reason_code"), str)
        and e["reason_code"]
        and isinstance(customer_data, dict)
        and isinstance(e.get("address", {}), dict)
        and isinstance(e.get("brand", "Demo"), str)
    ):
        raise ValueError("Malformed NDR")
    tenant = digest(key)
    phone = customer_data.get("phone")
    customer = store().mac(phone_key(phone, awb))
    with lock(customer), db() as c:
        r = c.execute(
            "SELECT id,awb,ndr FROM cases WHERE tenant=? AND ndr IN (?,?)",
            (tenant, ndr, "legacy:" + awb),
        ).fetchone()
        if r:
            if r["awb"] != awb:
                raise ValueError("Conflicting event")
            s, m = load(r["id"])
            if r["ndr"].startswith("legacy:"):
                s.update(customer=customer, ndr=ndr)
                c.execute("UPDATE cases SET ndr=? WHERE id=?", (ndr, s["id"]))
                store().save(s, m, c)
            return s, m
        opted = c.execute(
            "SELECT 1 FROM optouts WHERE tenant=? AND customer IN (?,?)",
            (tenant, customer, digest(str(phone or awb))),
        ).fetchone()
        if opted:
            c.execute("INSERT OR IGNORE INTO optouts VALUES(?,?)", (tenant, customer))
        brand = e.get("brand", "Demo")
        policy = config(brand)
        l = customer_data.get("preferred_language") or e.get("language") or "en"
        if l not in policy["languages"]:
            l = policy["languages"][0]
        now = time.time()
        s = dict(
            id=uuid.uuid4().hex,
            tenant=tenant,
            awb=awb,
            ndr=ndr,
            customer=customer,
            brand=brand,
            reason=e["reason_code"],
            city=e.get("address", {}).get("city", ""),
            language=l,
            status="opt_out" if opted else "open",
            policy=policy,
            created=now,
            attempted_at=e.get("attempted_at"),
            last_customer=now,
            reminded=False,
            timeline=[],
            demo=key == "demo",
            source="demo" if key == "demo" else source,
        )
        if phone and key == KEY and not opted:
            s["voice_number"] = voice.destination(phone)
        m = []
        record(s, "NDR received")
        if not opted:
            add(m, "agent", initial(s))
            s["contacted_at"] = time.time()
            record(s, "Chat opened")
        else:
            record(s, "Suppressed by customer opt-out")
        if key != "demo":
            c.execute(
                "INSERT OR IGNORE INTO credentials VALUES(?,?)",
                (tenant, store().enc(key)),
            )
        store().save(s, m, c)
        return s, m


def suppress(s, c):
    """Opt out locally before the carrier call, also if the carrier is down."""
    args = s["tenant"], s["customer"]
    c.execute("INSERT OR IGNORE INTO optouts VALUES(?,?)", args)
    for r in c.execute(
        "SELECT id,state,messages FROM cases WHERE tenant=? AND customer=? AND status!='opt_out'",
        args,
    ).fetchall():
        old, m = store().dec(r["state"]), store().dec(r["messages"])
        old.update(status="opt_out", pending=None, voice_number=None)
        record(old, "Customer opted out")
        c.execute("DELETE FROM jobs WHERE id=?", (old["id"],))
        if old["id"] != s["id"]:
            store().save(old, m, c)
    s.update(status="opt_out", pending=None, voice_number=None)


def dispatch(i):
    """Persist a receipt and clear the outbox atomically. Caller holds the customer lock."""
    s, m = load(i)
    with db() as c:
        job = c.execute("SELECT * FROM jobs WHERE id=?", (i,)).fetchone()
    if not job:
        return None
    a = job["action"]
    payload, reply = store().dec(job["payload"])
    try:
        if a == "reattempt" and not valid_date(
            payload["date"], datetime.now(IST).date()
        ):
            raise ValueError("Expired slot")
        if not s["demo"]:
            client(credential(s)).write(s["awb"], a, payload, job["token"])
    except Exception as err:
        permanent = (
            isinstance(err, ValueError)
            and not isinstance(err, requests.RequestException)
            or isinstance(err, requests.HTTPError)
            and err.response is not None
            and err.response.status_code in {400, 404, 409, 422}
        )
        s["sync_error"] = True
        record(
            s,
            "Carrier rejected · needs review"
            if permanent
            else "Carrier unavailable · retry queued",
        )
        with db() as c:
            if permanent:
                if a != "opt_out":
                    s.update(status="human", pending=None)
                c.execute("DELETE FROM jobs WHERE id=?", (i,))
            else:
                c.execute(
                    "UPDATE jobs SET attempts=attempts+1,due=? WHERE id=?",
                    (time.time() + min(900, 15 * 2 ** min(6, job["attempts"])), i),
                )
            store().save(s, m, c)
        raise HTTPException(
            503,
            "Carrier action needs review"
            if permanent
            else "Carrier unavailable. Action safely queued.",
        ) from None
    s.update(
        status="opt_out" if a == "opt_out" else "resolved",
        outcome=a,
        pending=None,
        confirmed=payload,
        sync_error=False,
    )
    if a != "opt_out":
        s["resolved_at"] = time.time()
        s["rescue_recorded"] = a in ("address_update", "prepaid", "reattempt")
    record(s, ("Demo · " if s["demo"] else "TMS acknowledged · ") + a)
    if reply:
        add(m, "agent", reply)
    with db() as c:
        store().save(s, m, c)
        c.execute("DELETE FROM jobs WHERE id=?", (i,))
    return reply


def replies(reply):
    return {"messages": [{"text": reply}] if reply else []}


def process(i, text):
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 2000 or "\0" in text:
        raise HTTPException(422, "Invalid message")
    with lock(load(i)[0]["customer"]):
        s, m = load(i)
        if s["status"] == "opt_out":
            return replies(None)
        if s["status"] == "syncing" and not wants_stop(text):
            if text.strip().casefold() != m[-1]["text"].strip().casefold():
                raise HTTPException(409, "Carrier action pending review")
            return replies(dispatch(i))
        if s["status"] in ("closed", "resolved") and not wants_stop(text):
            return replies(None)
        s["policy"] = config(s["brand"])
        before = s["status"]
        add(m, "customer", text)
        record(s, "Customer reply")
        s["last_customer"] = time.time()
        s["has_reply"] = True
        actions = []
        try:
            reply = step(
                s,
                text,
                lambda pin: (
                    pin in demo_pins()
                    if s["demo"]
                    else client(credential(s)).check(pin)
                ),
                lambda a, p: actions.append((a, p)),
            )
        except (requests.RequestException, RuntimeError):
            s["pending"] = None
            record(s, "Pincode lookup unavailable")
            save(s, m)
            raise HTTPException(
                503, "Pincode check unavailable. Please resend the address."
            ) from None
        if not actions:
            if before != s["status"]:
                record(s, s["status"])
            if reply:
                record(
                    s, "Confirmation requested" if s.get("pending") else "Agent reply"
                )
            add(m, "agent", reply)
            save(s, m)
            return replies(reply)
        a, p = actions[0]
        token = digest(
            json.dumps([s["tenant"], s["ndr"], s["awb"], a, p], sort_keys=True)
        )
        record(s, "Requested · " + a)
        with db() as c:
            if a == "opt_out":
                suppress(s, c)
            else:
                s.update(status="syncing", outcome=None)
            c.execute(
                "INSERT INTO jobs(id,action,payload,token,due) VALUES(?,?,?,?,?)",
                (i, a, store().enc([p, reply]), token, time.time()),
            )
            store().save(s, m, c)
        return replies(dispatch(i))


def demo_pins():
    # Derived service area of the supplied sample, never a substitute for carrier validation.
    from pilot_pins import PINS

    return PINS


def takeover(i, d):
    with lock(load(i)[0]["customer"]):
        s, m = load(i)
        if s["status"] not in ("open", "human"):
            raise HTTPException(403, "Cannot take over this case")
        text = d.get("text", "")
        if (
            not isinstance(text, str)
            or len(text) > 2000
            or re.search(COMMERCIAL, text, re.I)
        ):
            raise HTTPException(422, "Unsafe or invalid message")
        s["status"] = "open" if d.get("resume") is True else "human"
        s.update(pending=None, unclear=0, last_customer=time.time())
        s.pop("slot_draft", None)
        s.pop("address_draft", None)
        record(s, "Agent resumed" if s["status"] == "open" else "Operator takeover")
        add(m, "operator", text.strip())
        if text.strip():
            record(s, "Operator reply")
        save(s, m)
    return {"ok": True}


def retry():
    with db() as c:
        ids = c.execute(
            "SELECT id FROM jobs WHERE due<=? ORDER BY due LIMIT 25", (time.time(),)
        ).fetchall()
    for (i,) in ids:
        if STOP.is_set():
            return
        with lock(load(i)[0]["customer"]):
            try:
                dispatch(i)
            except HTTPException:
                continue


def tick():
    with db() as c:
        now = time.time()
        ids = c.execute(
            """SELECT id,customer FROM cases WHERE status='open'
            AND coalesce(json_extract(summary,'$.replied'),0)=0
            AND coalesce(json_extract(summary,'$.idle_at'),0) <= CASE WHEN json_extract(summary,'$.reminded') THEN ? ELSE ? END""",
            (
                now - int(os.getenv("HANDOFF_SECONDS", "3600")),
                now - int(os.getenv("REMINDER_SECONDS", "1800")),
            ),
        ).fetchall()
    for i, customer in ids:
        with lock(customer):
            s, m = load(i)
            if (
                s["status"] != "open"
                or s.get("has_reply")
                or any(x["role"] == "customer" for x in m)
            ):
                continue
            age = time.time() - s["last_customer"]
            if not s["reminded"] and age >= int(os.getenv("REMINDER_SECONDS", "1800")):
                add(m, "agent", TEXT[s["language"]][8])
                s["reminded"] = True
                record(s, "One reminder")
                save(s, m)
            elif s["reminded"] and age >= int(os.getenv("HANDOFF_SECONDS", "3600")):
                s.update(status="human", outcome="handoff")
                record(s, "No reply · human queue")
                number = s.pop("voice_number", None)
                if number and voice.destination(number):
                    s["voice"] = "dispatching"
                    record(s, "Voice attempt")
                    save(s, m)
                    try:
                        s["voice"] = voice.call(number)
                    except Exception:
                        s["voice"] = "unknown"
                    record(s, "Voice · " + s["voice"])
                save(s, m)


def poll_once():
    if not KEY:
        return 0
    count = skipped = 0
    for event in client(KEY).events():
        if STOP.is_set():
            return count
        try:
            start(event, KEY)
        except ValueError:
            skipped += 1
            continue
        count += 1
    with db() as c:
        c.execute(
            "INSERT OR REPLACE INTO metadata VALUES('poll',?)",
            (json.dumps(dict(at=time.time(), count=count, invalid=skipped)),),
        )
    return count


def worker(task, seconds):
    while not STOP.is_set():
        try:
            task()
        except Exception as e:
            log.warning("%s failed (%s)", task.__name__, type(e).__name__)
        STOP.wait(seconds)


def metrics(items):
    contacted = sum(bool(x["outbound"]) for x in items)
    resolved = [x for x in items if x.get("resolved_at") or x["status"] == "resolved"]
    durations = [
        x["resolved_at"] - x["created"] for x in resolved if x.get("resolved_at")
    ]
    rescued = sum(
        x.get("outcome") in ("reattempt", "address_update", "prepaid")
        or x.get("rescue_recorded", False)
        for x in resolved
    )
    cost = sum(
        x["outbound"] * float(os.getenv("MESSAGE_INR", "0.30"))
        + int(x.get("voice") == "accepted") * float(os.getenv("CALL_INR", "2"))
        for x in items
    )
    return dict(
        contacted=contacted,
        resolved=len(resolved),
        rescued=rescued,
        rescued_pct=round(rescued * 100 / contacted, 1) if contacted else 0,
        median_seconds=round(statistics.median(durations), 1) if durations else None,
        estimated_inr=round(cost, 2),
        inr_per_rescue=round(cost / rescued, 2) if rescued else None,
    )
