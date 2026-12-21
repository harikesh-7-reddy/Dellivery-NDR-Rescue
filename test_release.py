"""Deployment unit checks without a cloud account or billable resources."""

import tempfile, os, unittest, secrets, json, tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import deploy_ndr_rescue as deploy
import agent
from datetime import date


class Release(unittest.TestCase):
    def test_deploy_plan(self):
        self.enterContext(patch("builtins.print"))
        root = Path.cwd()
        with tempfile.TemporaryDirectory() as temp:
            self.enterContext(patch.object(deploy, "HOME", Path(temp)))
            self.enterContext(patch.object(deploy, "STATE", Path(temp) / "config.json"))
            state = deploy.settings()
            state.update(TMS_API_KEY=secrets.token_hex(16))
            args = SimpleNamespace(public_eval=False, org="personal", region=None)
            Path(temp, "fly.toml").write_bytes((root / "fly.toml").read_bytes())
            try:
                os.chdir(temp)
                with (
                    patch.object(deploy, "cli", return_value="fly"),
                    patch.object(deploy, "smoke") as smoke,
                    patch.object(
                        deploy, "execute", return_value=Mock(stdout="[]")
                    ) as calls,
                    patch("builtins.input", return_value="DEPLOY"),
                ):
                    deploy.deploy(state, args)
                    self.assertTrue(state["volume"])
                    self.assertFalse(state["public"])
                    self.assertEqual(smoke.call_count, 1)
                    rendered = Path("fly.local.toml").read_text()
                    config = tomllib.loads(rendered)
                    self.assertEqual(config["mounts"][0]["destination"], "/data")
                    self.assertEqual(
                        config["http_service"]["auto_stop_machines"], "off"
                    )
                    for call in calls.call_args_list:
                        for name in ("ADMIN_TOKEN", "APP_SECRET", "TMS_API_KEY"):
                            self.assertNotIn(state[name], str(call.args) + rendered)
                    self.assertIn(
                        "PUBLIC_MODE=false",
                        next(
                            x.kwargs["input"]
                            for x in calls.call_args_list
                            if "input" in x.kwargs
                        ),
                    )
                    calls.reset_mock()
                    calls.return_value = Mock(stdout=json.dumps([{"name": "ndr_data"}]))
                    deploy.deploy(state, args)
                    self.assertFalse(
                        any("create" in x.args[0] for x in calls.call_args_list)
                    )
            finally:
                os.chdir(root)

    def test_never_verify_unrelated_target(self):
        with self.assertRaises(RuntimeError):
            deploy.smoke(
                "https://unrelated.invalid", {"app": "ndr-rescue-123456789abc"}
            )

    def test_public_needs_confirmation(self):
        with (
            patch.object(deploy, "cli", return_value="fly"),
            patch.object(deploy, "execute") as calls,
            patch("builtins.input", return_value="NO"),
            self.assertRaises(RuntimeError),
        ):
            deploy.deploy(
                {"app": "ndr-rescue-123456789abc"},
                SimpleNamespace(public_eval=True, region=None),
            )
        calls.assert_not_called()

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
