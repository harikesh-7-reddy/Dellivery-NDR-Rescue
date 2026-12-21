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
