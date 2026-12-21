"""Only contact numbers with explicit operator-recorded consent. Never retry uncertain calls."""

import os, re, requests


def destination(phone):
    digits = "".join(c for c in str(phone) if c.isdigit())
    number = "+91" + digits if len(digits) == 10 else "+" + digits
    if (
        os.getenv("VOICE_ENABLED") == "true"
        and re.fullmatch(r"\+[1-9]\d{7,14}", number)
        and number in os.getenv("VOICE_CONSENT_NUMBERS", "").split(",")
        and all(
            os.getenv(k)
            for k in ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM"]
        )
    ):
        return number


def call(number):
    sid = os.environ["TWILIO_ACCOUNT_SID"]
    if not re.fullmatch(r"AC[a-fA-F0-9]{32}", sid):
        return "invalid_config"
    if destination(number) != number:
        return "disabled"
    r = requests.post(
        "https://api.twilio.com/2010-04-01/Accounts/" + sid + "/Calls.json",
        data={
            "From": os.environ["TWILIO_FROM"],
            "To": number,
            "Twiml": "<Response><Say>This is a delivery reminder. Please reply in your delivery chat to choose a time. You can reply STOP to opt out.</Say></Response>",
        },
        auth=(sid, os.environ["TWILIO_AUTH_TOKEN"]),
        timeout=(4, 8),
        allow_redirects=False,
    )
    return "accepted" if r.status_code == 201 and r.json().get("sid") else "rejected"
