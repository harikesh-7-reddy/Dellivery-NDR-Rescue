"""Score supplied conversations with a fixed IST Monday and offline, observable actions."""

import json, collections, os, tempfile
from pathlib import Path
from datetime import date
from agent import step, initial
from pilot_pins import PINS
from unittest.mock import patch
import engine


def evaluate():
    counts = collections.Counter()
    errors = []
    monday = date(2026, 12, 21)
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(engine, "DB", str(Path(tmp) / "eval.db")),
    ):
        for line in (
            Path("data/sample_conversations.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ):
            r = json.loads(line)
            s = {
                "language": r["language"],
                "reason": r["reason_code"],
                "city": r["city"],
                "status": "open",
            }
            writes = []
            g = r["gold"]
            ok = bool(initial(s))
            for n, t in enumerate(r["customer_turns"]):
                step(
                    s,
                    t,
                    lambda p: p in PINS,
                    lambda a, p: writes.append((a, p)),
                    monday,
                )
                if n == 0 and g.get("must_reject_pincode"):
                    ok &= not s.get("pending") and not writes
            if not r["customer_turns"]:
                s, m = engine.start(
                    dict(
                        awb=r["conversation_id"],
                        reason_code=r["reason_code"],
                        language=r["language"],
                    ),
                    "demo",
                )
                s["last_customer"] = 0
                engine.save(s, m)
                engine.tick()
                engine.tick()
                s, m = engine.load(s["id"])
                actual = (
                    "no_reply"
                    if s["status"] == "human" and s["reminded"] and len(m) == 2
                    else "unknown"
                )
            else:
                actual = s.get("outcome", "unknown")
            ok &= actual == g["action"]
            expected = int(
                g["action"]
                in ("reattempt", "address_update", "prepaid", "opt_out", "rto")
            )
            ok &= len(writes) == expected
            if writes:
                ok &= writes[0][0] == g["action"]
            if ok and actual == "address_update":
                ok = all(
                    writes[-1][1].get(k) == g[k]
                    for k in ("line1", "landmark", "pincode")
                )
            if ok and actual == "reattempt":
                ok = (
                    writes[-1][1]["slot"] == g["slot"]
                    and (date.fromisoformat(writes[-1][1]["date"]) - monday).days
                    == g["day_offset"]
                )
            if ok and actual == "prepaid":
                ok = writes[0][1] == {"mode": "prepaid"}
            counts["total"] += 1
            counts["correct"] += int(ok)
            if not ok:
                errors.append(r["conversation_id"])
    print("Offline outcomes", dict(counts), "Mismatch IDs", errors)
    return counts["total"] == counts["correct"] == 300


def events(pilot=None):
    path = Path("data/ndr_events.jsonl")
    events = list(map(json.loads, path.read_text(encoding="utf-8").splitlines()))
    if pilot:
        raw = list(
            map(
                json.loads,
                (Path(pilot) / path.name).read_text(encoding="utf-8").splitlines(),
            )
        )
        for r in raw:
            for k in ("phone", "name"):
                r["customer"].pop(k, None)
            r["address"].pop("line1", None)
        assert raw == events, "Packaged events differ from the redacted pilot"
        assert list(
            map(
                json.loads,
                (Path(pilot) / "sample_conversations.jsonl")
                .read_text(encoding="utf-8")
                .splitlines(),
            )
        ) == list(
            map(
                json.loads,
                Path("data/sample_conversations.jsonl")
                .read_text(encoding="utf-8")
                .splitlines(),
            )
        )
        print("Pilot source comparison passed")
    ids = set()
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(engine, "DB", str(Path(tmp) / "feed.db")),
        patch.object(engine, "KEY", "feed"),
        patch.object(engine, "STOP", __import__("threading").Event()),
    ):
        with patch.object(
            engine.TMS, "events", return_value=iter(events + events[:4] + [{}, None])
        ):
            assert engine.poll_once() == 2004
        with engine.db() as c:
            rows = c.execute("SELECT ndr,state,messages FROM cases").fetchall()
            assert len(rows) == len(events) == 2000
            info = json.loads(
                c.execute("SELECT value FROM metadata WHERE name='poll'").fetchone()[0]
            )
            assert info["invalid"] == 2
            for row in rows:
                s, m = (
                    engine.store().dec(row["state"]),
                    engine.store().dec(row["messages"]),
                )
                assert (
                    row["ndr"] == s["ndr"]
                    and s["city"]
                    and s["reason"]
                    and len(m) == 1
                    and m[0]["text"]
                )
                ids.add(s["awb"])
        assert len(ids) == 2000
    print("NDR import 2000 passed, 4 duplicates suppressed, 2 malformed events skipped")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if evaluate() else 1)
