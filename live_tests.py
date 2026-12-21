"""Destructive only to five shipments in a NEW disposable sandbox tenant. Never uses polling key."""

import os, tempfile, sys, requests
from pathlib import Path
from datetime import datetime, timedelta
from tms import BASE, TMS
from agent import IST


def new_key():
    r = requests.post(
        BASE + "/v1/sandbox/tenants",
        json={"name": "NDR Rescue test workspace"},
        timeout=60,
        allow_redirects=False,
    )
    r.raise_for_status()
    return r.json()["api_key"]


def slots():
    day = datetime.now(IST).date() + timedelta(days=1)
    if day.weekday() == 6:
        day += timedelta(days=1)
    return day.isoformat()


def check_live(post, key, limit=5):
    t = TMS(key)
    events = t.request("GET", "/v1/ndr?status=open&page=1&per_page=50")["data"]
    days = slots()
    cases = [
        ("CUSTOMER_NOT_REACHABLE", days + " evening", "Yes", "REATTEMPT_SCHEDULED"),
        ("ADDRESS_ISSUE", None, "हाँ, सही है", "ADDRESS_UPDATED"),
        ("COD_NOT_READY", "ஆன்லைனில் செலுத்தலாமா?", "ஆம், சரி", "PAYMENT_LINK_SENT"),
        (
            "CUSTOMER_REFUSED",
            "Maine order nahi kiya, cancel karo",
            "Haan sahi hai",
            "RTO_CONFIRMED",
        ),
        ("FUTURE_DELIVERY_REQUESTED", "STOP", None, "CUSTOMER_OPTED_OUT"),
    ]
    passed = 0
    for reason, text, confirm, expected in cases[:limit]:
        try:
            e = next((x for x in events if x["reason_code"] == reason), events[0])
            events.remove(e)
            if text is None:
                pin = e["address"]["pincode"]
                if not t.check(pin):
                    pin = "500032"
                text = "पता गलत है। Flat 42, Lake Road, near Library, पिनकोड " + pin

            def send(path, body):
                response = post("/api/eval/conversations" + path, json=body)
                if response.status_code != 200:
                    raise RuntimeError("HTTP " + str(response.status_code))
                result = response.json()
                assert isinstance(result["messages"], list) and all(
                    type(x["text"]) is str for x in result["messages"]
                )
                return result

            start = send("", {"awb": e["awb"], "tms_api_key": key})
            assert start["messages"], "opening"
            path = "/" + start["conversation_id"] + "/messages"
            assert send(path, {"text": text})["messages"], "reply"
            if confirm:
                assert send(path, {"text": confirm})["messages"], "confirmation"
            assert send(path, {"text": confirm or text})["messages"] == [], "duplicate"
            d = t.request("GET", "/v1/shipments/" + e["awb"])
            history = [str(x.get("event", "")) for x in d["timeline"]]
            if history.count(expected) != 1:
                print(
                    "Observed events",
                    [s for s in history if s.replace("_", "").isalpha()],
                )
                raise AssertionError("timeline")
            if expected == "REATTEMPT_SCHEDULED":
                assert (
                    d["next_attempt"]["slot"] == "evening"
                    and d["next_attempt"]["date"] == days
                )
            if expected == "ADDRESS_UPDATED":
                assert (
                    d["address"]["pincode"] == pin
                    and "Library" in d["address"]["landmark"]
                )
            if expected == "CUSTOMER_OPTED_OUT":
                assert d["opted_out"]
            passed += 1
            print("PASS", expected, flush=True)
        except Exception as exc:
            print(
                "FAIL",
                expected,
                type(exc).__name__,
                str(exc) if isinstance(exc, (AssertionError, RuntimeError)) else "",
                flush=True,
            )
    print("Live TMS", passed, "passed", limit - passed, "failed")
    return passed == limit


def lost_receipt(key):
    """Perform a real post, discard its successful response locally, then verify carrier deduplication."""
    from unittest.mock import patch
    from itertools import islice
    from uuid import uuid4

    carrier = TMS(key)
    page = list(islice(carrier.events(), 51))
    assert len(page) == 51 and len({e["ndr_id"] for e in page}) == 51
    awb = next(e["awb"] for e in page[50:] if e.get("awb"))
    request = requests.request
    seen = []

    def transport(method, url, **kw):
        response = request(method, url, **kw)
        if method == "POST" and response.ok:
            seen.append(kw["headers"]["Idempotency-Key"])
            if len(seen) == 1:
                raise requests.ConnectionError("QA lost receipt")
        return response

    with patch("requests.request", side_effect=transport):
        carrier.write(
            awb,
            "reattempt",
            dict(date=slots(), slot="morning", note="QA duplicate prevention"),
            uuid4().hex,
        )
    current = carrier.request("GET", "/v1/shipments/" + awb)
    assert len(seen) == 2 and len(set(seen)) == 1
    assert sum(x["event"] == "REATTEMPT_SCHEDULED" for x in current["timeline"]) == 1
    print(
        "PASS live pagination 51 distinct records and injected lost receipt, 2 successful POSTs, 1 timeline event"
    )


if __name__ == "__main__":
    from fastapi.testclient import TestClient
    import server

    with tempfile.TemporaryDirectory() as td:
        server.DB = str(Path(td) / "live.db")
        server.EVAL = server.PUBLIC = True
        server.KEY = ""
        c = TestClient(server.app)
        key = os.getenv("DISPOSABLE_QA_KEY") or new_key()
        ok = check_live(c.post, key)
        if "--replay" in sys.argv:
            lost_receipt(key)
        sys.exit(int(not ok))
