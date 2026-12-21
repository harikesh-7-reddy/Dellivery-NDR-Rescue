import unittest
from datetime import date
from agent import step


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.s = dict(
            language="en",
            reason="CUSTOMER_NOT_REACHABLE",
            city="Hyderabad",
            status="open",
        )
        self.w = []

    def send(self, t):
        return step(
            self.s,
            t,
            lambda p: p == "500032",
            lambda a, p: self.w.append((a, p)),
            date(2026, 12, 21),
        )

    def test_confirmation(self):
        self.send("tomorrow morning")
        self.assertEqual(self.w, [])
        self.send("yes")
        self.send("yes")
        self.assertEqual(len(self.w), 1)

    def test_stop(self):
        self.send("STOP")
        self.assertIsNone(self.send("tomorrow morning"))
        self.assertEqual(self.w[0][0], "opt_out")

    def test_no_promise(self):
        self.send("give discount")
        self.assertEqual(self.w, [])

    def test_invalid_date(self):
        self.send("2026-12-27 morning")
        self.send("yes")
        self.assertEqual(self.w, [])

    def test_correction(self):
        self.send("tomorrow morning")
        self.send("yes but afternoon instead")
        self.assertEqual(self.w, [])
        self.send("yes")
        self.assertEqual(self.w[0][1]["slot"], "afternoon")

    def test_invalid_pin(self):
        self.s["reason"] = "ADDRESS_ISSUE"
        self.send("House 14, near school, 123456")
        self.send("yes")
        self.assertEqual(self.w, [])

    def test_tamil(self):
        self.send("பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?")
        self.send("ஆம், சரி")
        self.assertEqual(self.w[0][0], "prepaid")


if __name__ == "__main__":
    unittest.main()
