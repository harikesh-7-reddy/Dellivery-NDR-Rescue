"""Deployment unit checks without a cloud account or billable resources."""

import unittest
from pathlib import Path
from unittest.mock import patch
import upgrade_ndr_rescue as deploy
import agent
from datetime import date


class Release(unittest.TestCase):
    def test_deploy_plan(self):
        calls = []

        def fake(cmd, capture=False, cwd=None):
            calls.append(cmd)
            if "config" in cmd:
                return Path("fly.toml").read_text()
            if "snapshots" in cmd:
                if "create" in cmd:
                    return None
                if any("create" in c for c in calls):
                    return '[{"ID":"vs_new","Status":"created"}]'
                return "[]"
            if "volumes" in cmd:
                return '[{"ID":"vol_ok","Region":"sin","Name":"ndr_data","AttachedMachineID":"machine1"}]'
            if "deploy" in cmd:
                self.assertIn("--update-only", cmd)
                self.assertIn("--ha=false", cmd)
                self.assertTrue((cwd / "migrations/002.sql").exists())
                self.assertFalse((cwd / "data").exists())
                self.assertFalse((cwd / ".env").exists())
                self.assertTrue(any("snapshots" in c and "create" in c for c in calls))
                return None
            self.fail("Unexpected cloud operation")

        with (
            patch.object(deploy, "cli", return_value="fly"),
            patch.object(deploy, "execute", side_effect=fake),
            patch.object(
                deploy, "smoke", return_value={"total": 2, "ids": []}
            ) as smoke,
            patch("builtins.print"),
        ):
            deploy.deploy(Path.cwd(), "private")
        self.assertEqual(smoke.call_count, 2)
        self.assertFalse(
            any("secrets" in c or "apps" in c or "private" in c for c in calls)
        )
        self.assertEqual(sum("deploy" in c for c in calls), 1)

    def test_never_verify_unrelated_target(self):
        with self.assertRaises(RuntimeError):
            deploy.smoke("https://unrelated.invalid", "private")

    def test_public_needs_confirmation(self):
        raw = (
            Path("fly.toml")
            .read_text()
            .replace("[env]", '[env]\n  PUBLIC_MODE = "true"')
        )
        with (
            patch.object(deploy, "execute", return_value=raw),
            self.assertRaises(RuntimeError),
        ):
            deploy.remote_config("fly")

    def test_weekday_and_payment_language(self):
        s = dict(status="open", reason="COD_NOT_READY", language="en")
        writes = []
        for t in ["I don't want to pay online", "Tuesday morning or Wednesday", "yes"]:
            agent.step(
                s, t, lambda x: False, lambda a, p: writes.append(a), date(2026, 12, 21)
            )
        self.assertFalse(writes)
        agent.step(
            s,
            "Wednesday evening",
            lambda x: False,
            lambda a, p: writes.append(a),
            date(2026, 12, 21),
        )
        self.assertEqual(s["pending"][1]["date"], "2026-12-23")


class EvaluatorVisibility(unittest.TestCase):
    def test_public_config_is_preserved_exactly(self):
        config = Path("fly.toml").read_text().replace(
            "[env]", '[env]\n  PUBLIC_MODE = "true"'
        )
        with patch.object(deploy, "execute", return_value=config):
            self.assertEqual(deploy.remote_config("fly", public_eval=True), config)

    def test_explicit_private_config_blocks_public_release(self):
        config = Path("fly.toml").read_text().replace(
            "[env]", '[env]\n  PUBLIC_MODE = "false"'
        )
        with patch.object(deploy, "execute", return_value=config):
            with self.assertRaises(RuntimeError):
                deploy.remote_config("fly", public_eval=True)

    def test_visibility_mismatch_stops_before_snapshot(self):
        from unittest.mock import Mock

        health = Mock(status_code=200)
        health.json.return_value = {"ok": True, "public_eval": True}
        with (
            patch.object(deploy, "cli", return_value="fly"),
            patch.object(deploy, "volume", return_value="fixture"),
            patch.object(deploy, "remote_config", return_value=""),
            patch("requests.get", return_value=health),
            patch.object(deploy, "snapshot") as snapshot,
            self.assertRaisesRegex(RuntimeError, "Evaluator access"),
        ):
            deploy.deploy(Path.cwd(), "fixture")
        snapshot.assert_not_called()

    def test_release_checks_against_local_application(self):
        import secrets
        import tempfile
        from fastapi.testclient import TestClient
        import engine, server, storage

        token = secrets.token_urlsafe(32)
        directory = self.enterContext(tempfile.TemporaryDirectory())
        path = str(Path(directory) / "test.db")
        self.addCleanup(storage._stores.pop, path, None)
        self.enterContext(patch.multiple(engine, DB=path, KEY=token))
        self.enterContext(patch.multiple(server, DB=path, KEY=token, ADMIN=token))
        client = TestClient(server.app)

        def route(method):
            def send(url, **kwargs):
                self.assertTrue(url.startswith(deploy.URL + "/"))
                self.assertFalse(kwargs.pop("allow_redirects"))
                kwargs.pop("timeout")
                r = client.request(method, url[len(deploy.URL):], **kwargs)
                from requests import Response
                result = Response()
                result.status_code = r.status_code
                result._content = r.content
                return result
            return send

        with patch("requests.get", route("GET")), patch("requests.post", route("POST")):
            for public, enabled in [(True, True), (False, True), (False, False)]:
                with patch.multiple(server, PUBLIC=public, EVAL=enabled):
                    result = deploy.smoke(deploy.URL, token, public_eval=public)
                    self.assertEqual(result["total"], 0)
