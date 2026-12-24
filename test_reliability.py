"""Exercise the real outbox and evaluator against a simulated carrier."""

import secrets
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from email.utils import formatdate
from pathlib import Path
from unittest.mock import patch

import requests
from fastapi import HTTPException
from fastapi.testclient import TestClient

import engine
import server
import storage
from test_workflow import event
from tms import TMS


def response(status, retry_after=None):
    result = requests.Response()
    result.status_code = status
    result._content = b"{}"
    if retry_after:
        result.headers["Retry-After"] = retry_after
    return result


class Reliability(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = str(Path(directory) / "recovery.db")
        self.addCleanup(storage._stores.pop, self.path, None)
        self.key = secrets.token_urlsafe(24)
        for module in (engine, server):
            self.enterContext(patch.multiple(module, DB=self.path, KEY=self.key))
        self.enterContext(patch.multiple(server, PUBLIC=True, EVAL=True))
        self.enterContext(patch.object(engine, "STOP", threading.Event()))
        self.clock = self.enterContext(patch.object(engine, "time", wraps=time))
        self.clock.time.return_value = time.time()
        self.http = self.enterContext(patch("tms.requests.request"))
        self.http.return_value = response(200)
        self.sleep = self.enterContext(patch("tms.time.sleep"))
        self.case = engine.start(event(), self.key)[0]["id"]
        engine.process(self.case, "pay with UPI")

    def jobs(self):
        with engine.db() as db:
            return [dict(row) for row in db.execute("SELECT * FROM jobs")]

    def unavailable(self, text="yes", key=None):
        with self.assertRaises(HTTPException) as error:
            engine.process(self.case, text, key)
        self.assertEqual(error.exception.status_code, 503)

    def test_duplicate_confirmations_respect_backoff_and_replay_receipt(self):
        client = TestClient(server.app)
        token = server.capability(self.case, "eval")
        url = f"/api/eval/conversations/{token}/messages"

        def confirm(key):
            body = {"text": "yes"}
            if key:
                body["message_id"] = key
            return client.post(url, json=body)

        with patch.object(TMS, "write", side_effect=requests.Timeout) as write:
            for key in ("confirm", "confirm", None):
                self.assertEqual(confirm(key).status_code, 503)
            self.assertEqual(confirm("new-turn").status_code, 409)
            write.assert_called_once()
        (job,) = self.jobs()
        self.assertEqual(job["attempts"], 1)
        self.assertEqual(job["due"], self.clock.time() + 15)
        self.clock.time.return_value = job["due"]
        engine.retry()
        before = engine.load(self.case)
        replay = confirm("confirm")
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json(), engine.replies(before[1][-1]["text"]))
        self.assertEqual(engine.load(self.case), before)
        self.assertEqual(self.jobs(), [])
        self.http.assert_called_once()

    def test_concurrent_copies_of_one_confirmation_share_one_receipt(self):
        barrier = threading.Barrier(8, timeout=5)

        def send(_):
            barrier.wait()
            return engine.process(self.case, "yes", "confirm")

        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(send, range(8)))
        self.assertTrue(responses[0]["messages"])
        self.assertEqual(responses, [responses[0]] * 8)
        self.http.assert_called_once()
        messages = engine.load(self.case)[1]
        self.assertEqual(sum(m["text"] == "yes" for m in messages), 1)
        self.assertEqual(self.jobs(), [])

    def test_two_workers_selecting_the_same_job_share_one_failure(self):
        with patch.object(TMS, "write", side_effect=requests.Timeout) as write:
            self.unavailable()
            self.clock.time.return_value += 15
            # Both workers read the same due row before either takes the lock.
            barrier = threading.Barrier(2, timeout=5)
            original_lock = engine.lock

            def wait_for_both(customer):
                barrier.wait()
                return original_lock(customer)

            with (
                patch.object(engine, "lock", wait_for_both),
                ThreadPoolExecutor(2) as pool,
            ):
                list(pool.map(lambda _: engine.retry(), range(2)))
            self.assertEqual(write.call_count, 2)  # Initial attempt plus one retry.
        (job,) = self.jobs()
        self.assertEqual(job["attempts"], 2)
        self.assertEqual(job["due"], self.clock.time() + 30)

    def test_rejected_key_cannot_receive_a_later_unkeyed_success(self):
        self.http.return_value = response(422)
        self.unavailable(key="old")
        self.assertEqual(self.jobs(), [])
        engine.takeover(self.case, {"resume": True})
        engine.process(self.case, "return it")
        self.http.return_value = response(200)
        engine.process(self.case, "yes")
        self.assertEqual(engine.load(self.case)[0]["outcome"], "rto")
        with self.assertRaises(HTTPException) as error:
            engine.process(self.case, "yes", "old")
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(self.http.call_count, 2)

    def test_rejected_key_cannot_dispatch_another_pending_job(self):
        self.http.return_value = response(422)
        self.unavailable(key="old")
        engine.takeover(self.case, {"resume": True})
        engine.process(self.case, "return it")
        with patch.object(TMS, "write", side_effect=requests.Timeout):
            self.unavailable(key="current")
        self.clock.time.return_value += 15
        self.http.return_value = response(200)
        with self.assertRaises(HTTPException) as error:
            engine.process(self.case, "yes", "old")
        self.assertEqual(error.exception.status_code, 409)
        self.http.assert_called_once()
        engine.process(self.case, "yes", "current")
        self.assertEqual(engine.load(self.case)[0]["outcome"], "rto")

    def test_stop_replaces_queued_writes_across_same_customer(self):
        sibling = engine.start(event(2), self.key)[0]["id"]
        engine.process(sibling, "return it")
        with patch.object(TMS, "write", side_effect=requests.Timeout):
            self.unavailable(key="payment")
            with self.assertRaises(HTTPException):
                engine.process(sibling, "yes", "return")
            self.unavailable("STOP", "stop")
        storage._stores.pop(self.path)
        self.assertEqual([j["action"] for j in self.jobs()], ["opt_out"])
        self.clock.time.return_value += 15
        engine.retry()
        self.http.assert_called_once()
        self.assertTrue(self.http.call_args.args[1].endswith("/opt-out"))
        for case in (self.case, sibling):
            state = engine.load(case)[0]
            self.assertEqual(state["status"], "opt_out")
            self.assertNotIn("pending_request", state)
            self.assertEqual(engine.process(case, "yes"), {"messages": []})
        self.assertEqual(self.jobs(), [])

    def test_crash_after_carrier_acceptance_reuses_exact_post(self):
        effects = set()

        def accept(method, url, **options):
            self.assertEqual(method, "POST")
            effects.add(options["headers"]["Idempotency-Key"])
            return response(200)

        self.http.side_effect = accept
        save = storage.Store.save

        def crash_before_commit(store, state, *args, **kwargs):
            if state.get("outcome") == "prepaid":
                raise RuntimeError("simulated crash")
            return save(store, state, *args, **kwargs)

        with patch.object(storage.Store, "save", crash_before_commit):
            with self.assertRaisesRegex(RuntimeError, "simulated crash"):
                engine.process(self.case, "yes", "confirm")
        storage._stores.pop(self.path)
        self.assertEqual(engine.load(self.case)[0]["status"], "syncing")
        engine.retry()
        engine.retry()
        first, second = self.http.call_args_list
        self.assertEqual(first, second)
        self.assertEqual(len(effects), 1)
        state, messages = engine.load(self.case)
        self.assertEqual(state["outcome"], "prepaid")
        actions = [entry["action"] for entry in state["timeline"]]
        self.assertEqual(actions.count("TMS acknowledged · prepaid"), 1)
        self.assertEqual(
            engine.process(self.case, "yes", "confirm"),
            engine.replies(messages[-1]["text"]),
        )
        self.assertEqual(self.jobs(), [])

    def test_long_retry_after_survives_reopen_without_blocking(self):
        self.http.side_effect = [response(429, "120"), response(200)]
        self.unavailable(key="confirm")
        self.sleep.assert_not_called()
        storage._stores.pop(self.path)
        self.clock.time.return_value += 119
        engine.retry()
        self.http.assert_called_once()
        self.clock.time.return_value += 1
        engine.retry()
        self.assertEqual(self.http.call_count, 2)
        self.assertEqual(self.jobs(), [])

    def test_busy_carrier_http_date_defers_the_job(self):
        now = int(self.clock.time())
        self.clock.time.return_value = now
        self.http.return_value = response(503, formatdate(now + 90, usegmt=True))
        with patch("tms.time.time", return_value=now):
            self.unavailable()
        self.sleep.assert_not_called()
        self.http.assert_called_once()
        self.assertEqual(self.jobs()[0]["due"], now + 90)

    def test_invalid_retry_hint_and_last_attempt_do_not_lose_the_job(self):
        self.http.side_effect = [response(429, "invalid")] * 5 + [response(429, "16")]
        self.unavailable()
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [1, 2, 4, 8, 16])
        self.assertEqual(self.jobs()[0]["due"], self.clock.time() + 16)
        self.assertEqual(self.http.call_count, 6)
        self.assertTrue(all(c == self.http.call_args for c in self.http.call_args_list))
