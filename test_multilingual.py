"""Synthetic delivery conversations. No keys, external writes or private pilot rows."""
from datetime import date
import os
import unittest
from unittest.mock import patch

import agent
import policy


class DeliveryTurns(unittest.TestCase):
    def setUp(self):
        self.fresh()

    def fresh(self, reason="CUSTOMER_NOT_REACHABLE"):
        self.case = dict(status="open", language="en", reason=reason, city="Hyderabad")
        self.actions = []

    def send(self, text, today=date(2026, 12, 21)):
        return agent.step(
            self.case, text, lambda p: p == "500032",
            lambda action, data: self.actions.append((action, data)), today,
        )

    def reject_then_confirm(self, text):
        self.send(text)
        self.assertEqual(self.case["status"], "open")
        self.assertFalse(self.case.get("pending"))
        self.send("yes")
        self.assertFalse(self.actions)

    def test_no_return_for_declined_slot(self):
        for text in ("நாளை காலை வேண்டாம்", "రేపు ఉదయం వద్దు", "cancel my delivery slot",
                     "kal shaam nahi", "कल सुबह नहीं", "రేపు ఉదయం కాదు", "not tomorrow evening"):
            with self.subTest(text=text):
                self.fresh()
                self.send("tomorrow morning")
                self.reject_then_confirm(text)
                self.assertFalse(self.case.get("slot_draft"))

    def test_missed_attempt_is_not_a_future_refusal(self):
        for text in ("Main ghar par nahi thi, kal shaam aao",
                     "I was not at home, tomorrow evening please",
                     "घर पर नहीं था, कल शाम आइए"):
            with self.subTest(text=text):
                self.fresh()
                self.send(text)
                self.assertFalse(self.actions)
                self.send("yes")
                self.assertEqual(len(self.actions), 1)
                self.assertEqual(self.actions[0][1]["slot"], "evening")

    def test_retract_return_in_five_languages(self):
        for text in ("don't return it", "वापस मत भेजो", "wapas mat bhejo",
                     "திருப்பி அனுப்ப வேண்டாம்", "వెనక్కి పంపవద్దు"):
            with self.subTest(text=text):
                self.fresh()
                self.send("cancel my order")
                self.assertEqual(self.case["pending"][0], "rto")
                self.reject_then_confirm(text)

    def test_declining_payment_keeps_contact_and_order_active(self):
        for text in ("Don't send me a payment link", "Do not send a UPI link",
                     "I don't want the payment link", "payment link mat bhejo",
                     "पेमेंट लिंक मत भेजो", "ஆன்லைன் வேண்டாம்", "ఆన్లైన్ వద్దు"):
            with self.subTest(text=text):
                self.fresh("COD_NOT_READY")
                self.send("pay online")
                self.reject_then_confirm(text)

    def test_contact_stop_is_immediate_and_final(self):
        for text in ("STOP", "do not send me anything", "no more msgs", "don't send me any more messages", "मैसेज मत भेजो",
                     "msg mat bhejo", "செய்திகள் அனுப்ப வேண்டாம்", "సందేశాలు పంపొద్దు",
                     "STOP, don't send me a payment link"):
            with self.subTest(text=text):
                self.fresh()
                self.send("tomorrow morning")
                self.send(text)
                self.assertEqual(self.case["status"], "opt_out")
                self.assertIsNone(self.send("yes"))
                self.assertIsNone(self.send("STOP"))
                self.assertEqual(self.actions, [("opt_out", {})])

    def test_alternatives_clear_the_old_draft(self):
        for text in ("రేపు ఉదయం లేదా సాయంత్రం", "రేపు లేదా ఎల్లుండి ఉదయం",
                     "tomorrow 6 pm or 8 am", "tomorrow morning or 6 pm",
                     "kal ya parso subah", "repu udayam or saayantram",
                     "naalai kaalai or maalai", "today or in two days afternoon",
                     "कल या परसों शाम", "இன்று காலை அல்லது மாலை"):
            with self.subTest(text=text):
                self.fresh()
                self.send("tomorrow evening")
                self.reject_then_confirm(text)
                self.assertFalse(self.case.get("slot_draft"))

    def test_native_digits_and_split_address(self):
        for pin in ("५०००३२", "௫௦௦௦௩௨", "౫౦౦౦౩౨"):
            with self.subTest(pin=pin):
                self.fresh("ADDRESS_ISSUE")
                self.send("Flat 21")
                self.send("near Library")
                self.send(pin)
                self.assertEqual(self.case["pending"][1]["pincode"], "500032")
                self.assertFalse(self.actions)
                self.send("हाँ")
                self.assertEqual(self.actions[0][0], "address_update")
                self.assertEqual(self.actions[0][1]["landmark"], "Library")

    def test_two_distinct_pins_need_clarification(self):
        self.fresh("ADDRESS_ISSUE")
        self.reject_then_confirm("Flat 21, near Library, 500033 or 500032")

    def test_time_correction_in_another_language(self):
        self.send("tomorrow morning")
        response = self.send("అవును, కానీ సాయంత్రం")
        self.assertIn("సాయంత్రం", response)
        self.assertFalse(self.actions)
        self.send("ஆம், சரி")
        self.send("yes")
        self.assertEqual(len(self.actions), 1)
        self.assertEqual(self.actions[0][1]["slot"], "evening")

    def test_day_and_time_can_arrive_separately_on_address_case(self):
        for day, time, language in (("రేపు", "మధ్యాహ్నం", "te"),
                                    ("naalai", "mathiyam", "ta"),
                                    ("कल", "दोपहर", "hi"), ("kal", "dopahar", "hinglish")):
            with self.subTest(day=day):
                self.fresh("ADDRESS_ISSUE")
                self.send(day)
                self.send(time)
                self.assertFalse(self.actions)
                self.assertEqual(self.case["language"], language)
                self.send("yes")
                self.assertEqual(self.actions[0][1]["date"], "2026-12-22")
                self.assertEqual(self.actions[0][1]["slot"], "afternoon")

    def test_language_only_turn_repeats_summary_without_writing(self):
        self.send("tomorrow evening")
        for lang, text in (("te", "తెలుగులో చెప్పండి"), ("hi", "हिंदी में"),
                           ("ta", "தமிழில் சொல்லுங்கள்"), ("hinglish", "Hinglish please"),
                           ("en", "English please")):
            response = self.send(text)
            self.assertIn("2026-12-22", response)
            self.assertEqual(self.case["language"], lang)
            self.assertIn(policy.say(self.case, "evening"), response)
            self.assertFalse(self.actions)
        self.send("yes")
        self.assertEqual(len(self.actions), 1)

    def test_unsupported_language_routes_to_staff(self):
        self.case["policy"] = dict(policy.DEFAULT, languages=["en"])
        self.send("tomorrow evening")
        self.send("తెలుగులో చెప్పండి")
        self.assertEqual(self.case["status"], "human")
        self.assertIsNone(self.send("yes"))
        self.assertEqual(self.actions, [])

    def test_code_switch_never_overrides_sunday_rule(self):
        self.send("రేపు ఉదయం", date(2026, 12, 26))
        self.send("हाँ", date(2026, 12, 26))
        self.assertFalse(self.actions)

    def test_romanized_telugu_and_tamil_day_after_tomorrow(self):
        for text in ("ellundi udayam", "naalai marunaal kaalai", "நாளை மறுநாள் காலை"):
            with self.subTest(text=text):
                self.fresh()
                self.send(text)
                self.send("yes")
                self.assertEqual(self.actions[0][1]["date"], "2026-12-23")

    def test_date_and_clock_agree_or_ask(self):
        self.send("tomorrow evening at 6 pm")
        self.send("yes")
        self.assertEqual(self.actions[0][1]["slot"], "evening")
        self.fresh()
        self.reject_then_confirm("tomorrow evening at 9 am")

    def test_romanized_negation_is_not_a_new_confirmation(self):
        self.send("kal shaam")
        self.reject_then_confirm("nhi, kal subah nahi")

    def test_native_digit_pin_rejects_leading_zero(self):
        self.fresh("ADDRESS_ISSUE")
        self.reject_then_confirm("Flat 21, near Library, ००००००")

    def test_every_request_and_confirmation_language_pair(self):
        requests = ("tomorrow evening", "कल शाम", "kal shaam", "நாளை மாலை", "రేపు సాయంత్రం")
        confirmations = ("yes", "हाँ", "haan ji", "ஆம்", "అవును")
        for request in requests:
            for confirm in confirmations:
                with self.subTest(request=request, confirm=confirm):
                    self.fresh()
                    self.send(request)
                    self.assertFalse(self.actions)
                    self.send(confirm)
                    self.send(confirm)
                    self.assertEqual(len(self.actions), 1)
                    action, payload = self.actions[0]
                    self.assertEqual(action, "reattempt")
                    self.assertEqual(payload["date"], "2026-12-22")
                    self.assertEqual(payload["slot"], "evening")


class EvaluatorIntegration(unittest.TestCase):
    """Run the actual FastAPI evaluator endpoints against an isolated mock carrier."""

    def test_switch_confirm_and_opt_out_through_public_evaluator(self):
        import secrets
        import tempfile
        from pathlib import Path
        from fastapi.testclient import TestClient
        import engine
        import server
        from tms import TMS

        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "chat.db")
            with (
                patch.multiple(server, PUBLIC=True, EVAL=True, DB=db_path, KEY=""),
                patch.multiple(engine, DB=db_path, KEY=""),
                patch.object(TMS, "events") as events,
                patch.object(TMS, "write") as write,
            ):
                client = TestClient(server.app)
                events.return_value = iter([dict(
                    awb="DEMO23", ndr_id="SYNTHETIC23", reason_code="COD_NOT_READY",
                    language="hi", customer={}, address={"city": "Hyderabad"},
                )])
                base = "/api/eval/conversations"
                body = dict(awb="DEMO23", tms_api_key=secrets.token_urlsafe(24))
                response = client.post(base, json=body)
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(set(data), {"conversation_id", "messages"})
                url = base + "/" + data["conversation_id"] + "/messages"

                def send(text):
                    r = client.post(url, json={"text": text})
                    self.assertEqual(r.status_code, 200)
                    return r.json()["messages"]

                send("Don't send me a payment link")
                send("yes")
                write.assert_not_called()
                send("pay online")
                self.assertIn(policy.say({"language": "ta"}, "prepaid"),
                              send("தமிழில் சொல்லுங்கள்")[0]["text"])
                write.assert_not_called()
                self.assertTrue(send("అవును"))
                self.assertEqual(send("అవును"), [])
                self.assertEqual(write.call_count, 1)
                self.assertEqual(write.call_args.args[1], "prepaid")
                self.assertTrue(send("సందేశాలు పంపొద్దు"))
                self.assertEqual(send("yes"), [])
                self.assertEqual(send("STOP"), [])
                self.assertEqual(write.call_count, 2)
                self.assertEqual(write.call_args.args[1], "opt_out")


class BrowserEnvironment(unittest.TestCase):
    def test_blank_browser_path_selects_managed_browser(self):
        import browser_tests
        for value, expected in (("", None), ("   ", None), ("C:/Browser/chrome.exe", "C:/Browser/chrome.exe")):
            with self.subTest(path=value), patch.dict(os.environ, BROWSER_PATH=value), \
                    patch.object(browser_tests, "sync_playwright") as runner, patch.object(browser_tests, "check"):
                browser_tests.main()
                runner.return_value.__enter__.return_value.chromium.launch.assert_called_once_with(
                    executable_path=expected, headless=True
                )
