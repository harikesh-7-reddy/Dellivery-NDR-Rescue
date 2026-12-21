"""Behavior tests use fresh case IDs/DBs and no provider accounts."""

import os, secrets, sqlite3, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import agent, engine, server, storage, upgrade_ndr_rescue as installer
from test_workflow import event
from tms import TMS


class Conversation(unittest.TestCase):
    def setUp(self):
        self.s = dict(
            status="open",
            language="en",
            reason="CUSTOMER_NOT_REACHABLE",
            city="Hyderabad",
        )
        self.w = []

    def say(self, text):
        return agent.step(
            self.s,
            text,
            lambda p: p == "500032",
            lambda a, b: self.w.append((a, b)),
            date(2026, 12, 21),
        )

    def test_correct_latest(self):
        self.assertIn("evening", self.say("I am at work, come tomorrow evening"))
        self.assertIn("morning", self.say("Actually, morning is better"))
        self.assertFalse(self.w)
        self.say("Yes, confirm it")
        self.assertEqual(
            [(a, p["date"], p["slot"]) for a, p in self.w],
            [("reattempt", "2026-12-22", "morning")],
        )

    def test_revoke_day(self):
        self.say("tmrw evng pls")
        self.assertTrue(self.s.get("pending"))
        self.say("No, not tomorrow")
        self.say("yes, confirm it")
        self.assertFalse(self.w)
        self.assertFalse(self.s.get("slot_draft", {}).get("date"))

    def test_future_limits(self):
        for msg in ("Deliver on Sunday", "Deliver next week"):
            answer = self.say(msg)
            self.assertIn("2026-12-24", answer)
            self.assertNotIn("2026-12-25", answer)
        self.assertFalse(self.s.get("pending"))

    def test_missing_address_fields(self):
        self.say("I moved to another address")
        self.assertIn("landmark", self.say("Flat 21").lower())
        self.assertIn("six-digit", self.say("near Metro").lower())
        self.say("My pincode is incorrect")
        self.assertIn("pincode", self.say("12345"))
        self.say("500032")
        self.say("yes")
        self.assertEqual(
            self.w,
            [
                (
                    "address_update",
                    dict(
                        line1="Flat 21",
                        landmark="Metro",
                        city="Hyderabad",
                        pincode="500032",
                    ),
                )
            ],
        )

    def test_insufficient_cash(self):
        self.assertIn("prepaid", self.say("I don't have cash today"))
        self.assertIsNone(self.s.get("pending"))
        self.say("Can I pay online?")
        self.say("Yes, confirm it")
        self.assertEqual(self.w, [("prepaid", {"mode": "prepaid"})])

    def test_deny_then_keep(self):
        self.s["reason"] = "NOT_ORDERED"
        self.say("I never ordered this")
        self.assertEqual(self.s["pending"][0], "rto")
        self.say("I don't want to cancel")
        self.say("yes")
        self.assertFalse(self.w)

    def test_refusal_confirmed(self):
        self.say("I don't want this parcel")
        self.assertFalse(self.w)
        self.say("yes")
        self.assertEqual(self.w[0][0], "rto")

    def test_multiple_intents(self):
        self.assertIn("one change", self.say("Send UPI link and deliver tmrw morning"))
        self.say("ok")
        self.assertFalse(self.w)

    def test_repeated_topic(self):
        a = self.say("What is the weather?")
        b = self.say("What is the weather?")
        self.assertNotEqual(a, b)
        self.assertIn("delivery", a)
        self.assertFalse(self.w)

    def test_hindi_change_of_mind(self):
        self.say("कल शाम आना")
        self.say("कल नहीं")
        self.assertFalse(self.s.get("pending"))
        self.say("परसों दोपहर आइए")
        self.say("ठीक है")
        self.assertEqual(self.w[0][1]["date"], "2026-12-23")
        self.assertEqual(self.w[0][1]["slot"], "afternoon")

    def test_hinglish_does_not_cancel(self):
        self.say("Wapas bhej do")
        self.say("Cancel nahi karna")
        self.say("haan")
        self.assertFalse(self.w)
        self.say("Kal subah aana")
        self.say("Haan ji")
        self.assertEqual(self.w[0][0], "reattempt")

    def test_tamil_decline_then_agent(self):
        self.say("நாளை மாலை வாருங்கள்")
        self.say("இல்லை")
        self.assertIn("குழு", self.say("மனிதரிடம் பேச வேண்டும்"))
        self.assertEqual(self.s["status"], "human")
        self.assertFalse(self.w)

    def test_telugu_reschedule(self):
        self.assertIn("సాయంత్రం", self.say("రేపు సాయంత్రం రండి"))
        self.say("అవును")
        self.assertEqual(self.s["language"], "te")
        self.assertEqual(self.w[0][1]["date"], "2026-12-22")

    def test_language_switch(self):
        self.say("Tomorrow")
        self.assertIn("सुबह", self.say("सुबह"))
        self.say("ஆம், சரி")
        self.assertEqual(self.s["language"], "ta")
        self.assertEqual(len(self.w), 1)

    def test_clock_prefers_window(self):
        msg = self.say("Tomorrow at 6 pm please")
        self.assertIn("evening", msg)
        self.assertNotIn("6 pm", msg)
        self.assertFalse(self.w)

    def test_frustration_then_human(self):
        self.assertIn("sorry", self.say("I'm frustrated, waited all day"))
        self.say("I want to talk to a person")
        self.assertEqual(self.s["status"], "human")
        self.assertIsNone(self.say("cancel it"))


class Inbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "v2.db")
        self.key = secrets.token_urlsafe(16)
        self.token = secrets.token_urlsafe(24)
        for mod in (server, engine):
            self.enterContext(patch.multiple(mod, DB=self.path, KEY=self.key))
        self.enterContext(patch.multiple(server, ADMIN=self.token, _attempts={}))
        self.c = TestClient(server.app)
        self.h = {"Authorization": "Bearer " + self.token}
        self.i = engine.start(event(), self.key)[0]["id"]

    def post(self, path, d, key):
        return self.c.post(path, json=d, headers={**self.h, "Idempotency-Key": key})

    def test_demo_click_replay(self):
        r = self.post("/api/demo", {"customer_name": "QA Operator"}, "demo-1").json()
        self.assertEqual(
            self.post("/api/demo", {"customer_name": "QA Operator"}, "demo-1").json(), r
        )
        self.assertEqual(
            self.post("/api/demo", {"customer_name": "Other"}, "demo-1").status_code,
            409,
        )
        self.assertEqual(len(server.summaries()), 2)

    def test_message_receipts_restart(self):
        path = "/api/chat/" + self.i
        body = {"text": "Can I pay online?"}
        first = self.post(path, body, "turn-1").json()
        previous = engine.load(self.i)
        storage._stores.pop(self.path)
        self.assertEqual(self.post(path, body, "turn-1").json(), first)
        self.assertEqual(previous, engine.load(self.i))
        self.assertEqual(self.post(path, {"text": "cancel"}, "turn-1").status_code, 409)
        self.post(path, body, "turn-2")
        self.assertEqual(
            [x["role"] for x in engine.load(self.i)[1]].count("customer"), 2
        )

    def test_concurrent_message_id(self):
        with ThreadPoolExecutor(4) as pool:
            results = list(
                pool.map(
                    lambda _: engine.process(self.i, "cancel", "one-turn"), range(4)
                )
            )
        self.assertEqual(len(engine.load(self.i)[1]), 3)
        self.assertEqual(results, [results[0]] * 4)

    def test_receipt_ack(self):
        engine.process(self.i, "UPI link please", "first")
        with patch.object(TMS, "write") as call:
            ack = engine.process(self.i, "yes", "second")
            self.assertEqual(ack, engine.process(self.i, "yes", "second"))
            call.assert_called_once()
        self.assertEqual(engine.load(self.i)[0]["payment_mode"], "prepaid")

    def test_operator_replay_and_resume(self):
        from live_tests import slots

        engine.process(self.i, slots() + " evening")
        engine.takeover(self.i, {"text": "Checking"}, "human")
        engine.takeover(self.i, {"text": "Checking"}, "human")
        self.assertEqual(
            len([x for x in engine.load(self.i)[1] if x["role"] == "operator"]), 1
        )
        engine.takeover(self.i, {"resume": True}, "resume")
        engine.process(self.i, "morning is better")
        p = engine.load(self.i)[0]["pending"][1]
        self.assertEqual((p["date"], p["slot"]), (slots(), "morning"))

    def test_contact_replies_after_reminder(self):
        s, m = engine.load(self.i)
        s["last_customer"] = 0
        engine.save(s, m)
        engine.tick()
        engine.process(self.i, "hello")
        s, m = engine.load(self.i)
        s["last_customer"] = 0
        engine.save(s, m)
        engine.tick()
        s, m = engine.load(self.i)
        self.assertEqual(s["status"], "open")
        self.assertEqual(sum(x["action"] == "One reminder" for x in s["timeline"]), 1)

    def test_rekeyed_poll_and_new_attempt(self):
        e = event(5)
        e.update(attempt_no=1)
        s, m = engine.start(e, self.key)
        e["ndr_id"] = "new-event"
        self.assertEqual(engine.start(e, self.key)[0]["id"], s["id"])
        e.update(attempt_no=2, ndr_id="later")
        self.assertNotEqual(engine.start(e, self.key)[0]["id"], s["id"])

    def test_no_name_in_summary(self):
        name = "Nitya Test"
        r = self.post("/api/demo", dict(customer_name=name), "d").json()
        self.assertFalse(any(name in str(row) for row in server.summaries()))
        result = self.post(
            "/api/inbox", dict(workspace="demo", search="nitya"), "filter"
        ).json()
        self.assertEqual(result["items"][0]["customer_name"], name)
        self.assertNotIn("name_box", result["items"][0])
        self.assertEqual(
            self.post(
                "/api/inbox", dict(workspace="sandbox", search="nitya"), "filter"
            ).json()["total"],
            0,
        )
        link = (
            self.post("/api/link/" + r["s"]["id"], {}, "link")
            .json()["fragment"]
            .split("=")[1]
        )
        self.assertNotIn(
            name, self.c.get("/api/customer", headers={"X-Chat-Token": link}).text
        )

    def test_metric_denominator(self):
        items = [dict(status="open", outbound=1, created=0) for _ in range(2003)]
        items[0].update(status="resolved", outcome="reattempt", resolved_at=60)
        items[1].update(status="resolved", outcome="rto", resolved_at=120)
        items[2]["outbound"] = 7
        items.append(dict(status="opt_out", outbound=0, created=0))
        with patch.dict(os.environ, {"MESSAGE_INR": "0.30"}):
            m = engine.metrics(items)
        self.assertEqual(
            (m["contacted"], m["rescued_pct"], m["median_seconds"]), (2003, 0.0499, 90)
        )
        self.assertEqual(
            (m["resolved"], m["rescued"], m["inr_per_rescue"], m["review"]),
            (2, 1, 602.7, True),
        )

    def test_logout_revocation_and_expiry(self):
        self.c.post("/api/login", json={"token": self.token})
        cookie = self.c.cookies.get("ndr")
        self.c.post("/api/logout", json={})
        self.assertEqual(
            self.c.get("/api/list", headers={"Cookie": "ndr=" + cookie}).status_code,
            401,
        )
        self.c.post("/api/login", json={"token": self.token})
        with engine.db() as c:
            c.execute("UPDATE sessions SET expires=0")
        self.assertEqual(self.c.get("/api/list").status_code, 401)

    def test_login_rate_limit(self):
        with patch.object(server, "_attempts", {}):
            for _ in range(10):
                self.assertEqual(
                    self.c.post("/api/login", json={"token": "invalid"}).status_code,
                    401,
                )
            self.assertEqual(
                self.c.post("/api/login", json={"token": "invalid"}).status_code, 429
            )

    def test_v1_backup(self):
        with engine.db() as c:
            c.execute("DROP TABLE sessions")
            c.execute("DROP TABLE attempts")
            c.execute("DROP TABLE requests")
            c.execute("PRAGMA user_version=1")
        original = engine.load(self.i)
        storage._stores.pop(self.path)
        self.assertEqual(engine.load(self.i), original)
        backups = list(Path(self.path).parent.glob("*.pre-v2-*.sqlite"))
        self.assertEqual(len(backups), 1)
        c = sqlite3.connect(backups[0])
        try:
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 1)
        finally:
            c.close()

    def test_wrong_volume(self):
        with (
            patch.object(
                installer,
                "execute",
                return_value='[{"Region":"bom","Name":"ndr_data","ID":"vol_other"}]',
            ),
            self.assertRaises(RuntimeError),
        ):
            installer.volume("fly")

    def test_snapshot_not_ready(self):
        with (
            patch.object(
                installer,
                "execute",
                return_value='[{"id":"vs_old","status":"created"}]',
            ),
            patch.object(installer.time, "sleep"),
            self.assertRaises(RuntimeError),
        ):
            installer.snapshot("fly", "vol_test")

    def test_permission_recovery(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch.dict(os.environ, {"LOCALAPPDATA": td, "NDR_QA_REEXEC": "0"}),
            patch.object(
                installer.venv.EnvBuilder,
                "create",
                side_effect=[PermissionError(), None],
            ) as make,
            patch.object(installer, "execute"),
            patch.object(installer.subprocess, "call", return_value=0),
            patch("builtins.print"),
            self.assertRaises(SystemExit) as stop,
        ):
            installer.bootstrap(Path(td))
        self.assertEqual(stop.exception.code, 0)
        self.assertEqual(make.call_count, 2)
