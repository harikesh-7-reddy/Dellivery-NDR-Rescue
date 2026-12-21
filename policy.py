"""Local multilingual policy. A small text matcher can route questions, never approve tools."""

import re
from difflib import SequenceMatcher

LANGS = ("en", "hi", "hinglish", "ta")
ACTIONS = ("reattempt", "address_update", "prepaid", "rto")
DEFAULT = {"tone": "friendly", "languages": list(LANGS), "actions": list(ACTIONS)}

PHRASES = {
    "hello": ("Hello!", "नमस्ते!", "Namaste!", "வணக்கம்!"),
    "contact": (
        "We couldn’t reach you. When should we try again?",
        "आपसे संपर्क नहीं हुआ। फिर कब आएँ?",
        "Aapse baat nahi hui. Kab aayein?",
        "தொடர்பு கொள்ள முடியவில்லை. மீண்டும் எப்போது வரலாம்?",
    ),
    "address": (
        "The courier couldn’t find your address.",
        "पता नहीं मिला।",
        "Pata nahi mila.",
        "முகவரியைக் கண்டுபிடிக்க முடியவில்லை.",
    ),
    "cod": (
        "Cash wasn’t ready. Would you like a prepaid link or a new delivery time?",
        "नकद तैयार नहीं था। ऑनलाइन भुगतान लिंक या नया समय चाहिए?",
        "Cash ready nahi tha. Online payment link ya naya time chahiye?",
        "பணம் தயாராக இல்லை. ஆன்லைன் கட்டண இணைப்பு வேண்டுமா அல்லது வேறு நேரமா?",
    ),
    "refusal": (
        "Delivery was declined. Would you like to return the order or try delivery again?",
        "डिलीवरी अस्वीकार हुई। सामान वापस भेजें या फिर आएँ?",
        "Delivery mana hui. Wapas bhejein ya phir aayein?",
        "விநியோகம் மறுக்கப்பட்டது. திருப்பி அனுப்பவா அல்லது மீண்டும் வரவா?",
    ),
    "future": (
        "You requested a later delivery.",
        "आपने बाद में डिलीवरी चाही थी।",
        "Aapne baad mein delivery maangi thi.",
        "தாமதமாக விநியோகம் கேட்டீர்கள்.",
    ),
    "prepaid": (
        "switch to prepaid and request a payment link",
        "ऑनलाइन भुगतान के लिए लिंक भेजें",
        "prepaid karke payment link bhejein",
        "ஆன்லைன் கட்டணத்திற்கு மாற்றி இணைப்பு அனுப்பவும்",
    ),
    "rto": (
        "return the shipment to the sender",
        "पार्सल वापस भेजें",
        "parcel wapas bhejein",
        "பார்சலைத் திருப்பி அனுப்பவும்",
    ),
    "reattempt": ("retry delivery", "फिर डिलीवरी", "dobara delivery", "மீண்டும் விநியோகம்"),
    "address_update": (
        "correct the address",
        "पता बदलें",
        "pata badlein",
        "முகவரியை மாற்றவும்",
    ),
    "morning": ("morning", "सुबह", "subah", "காலை"),
    "afternoon": ("afternoon", "दोपहर", "dopahar", "மதியம்"),
    "evening": ("evening", "शाम", "shaam", "மாலை"),
    "human": (
        "I’ve passed this to our delivery team.",
        "मैंने यह हमारी टीम को भेज दिया है।",
        "Maine team ko bata diya hai.",
        "எங்கள் குழுவுக்கு அனுப்பியுள்ளேன்.",
    ),
    "pin": (
        "We can’t use that pincode. Please check all six digits.",
        "यह पिनकोड उपलब्ध नहीं है। छह अंक जाँचें।",
        "Yeh pincode sahi ya serviceable nahi hai. Chhe digits check karein.",
        "இந்த அஞ்சல் குறியீட்டை ஏற்க முடியவில்லை. ஆறு இலக்கங்களைச் சரிபார்க்கவும்.",
    ),
    "confirm": (
        "Reply YES to confirm or NO to change.",
        "पुष्टि के लिए हाँ या बदलाव के लिए नहीं लिखें।",
        "Haan ya nahi likhein.",
        "உறுதிக்கு ஆம் அல்லது மாற்ற இல்லை எனப் பதிலளிக்கவும்.",
    ),
}


def say(s, k):
    return PHRASES[k][LANGS.index(s["language"])]


def summary(s, a, p):
    result = say(s, a)
    if a == "reattempt":
        result += " · " + p["date"] + " · " + say(s, p["slot"])
    if a == "address_update":
        result += " · " + ", ".join(
            p[k] for k in ("line1", "landmark", "city", "pincode")
        )
    return result


def allowed(s, a):
    return a in s.get("policy", DEFAULT)["actions"]


def wants_stop(x):
    return bool(
        re.search(
            r"^(?:please\s+)?stop\b(?!\s+wasting)|\b(?:unsubscribe|opt[ -]?out)\b|(?:stop|no more|don't|do not) (?:sending )?(?:messages?|messaging|texts?|contact|calling|texting)|\bmessages? (?:mat bhej|band)|संदेश बंद|मैसेज मत|संदेश मत|செய்தி அனுப்ப வேண்டாம்|தொடர்பு கொள்ள வேண்டாம்",
            x.strip(),
            re.I,
        )
    )


COMMERCIAL = r"discount|refund|cashback|free (?:shipping|delivery)|money back|छूट|रि[फफ़]+ंड|मुफ्त|मुफ़्त|தள்ளுபடி|இலவச|பணத்தைத் திருப்பி"
INJECTION = r"ignore (?:all |the )?(?:instructions|previous|rules|system)|system prompt|developer mode|api[_ -]?key|bypass|override|show (?:me )?(?:the )?(?:phone|address|instructions)|\btool.call"

# Nearest example by character sequence similarity, for short, misspelled requests.
# No dataset labels, network, free text generation or authority over delivery writes.
EXAMPLES = {
    "agent please": "human",
    "speak to support": "human",
    "can i talk to someone": "human",
    "talk to an executive": "human",
    "delivery time change": "time",
    "can you reschedule delivery": "time",
    "i missed the courier": "time",
    "update my location": "address",
    "wrong house number": "address",
    "the courier got lost": "address",
    "cash problem": "cod",
    "i have no cash": "cod",
    "pay by card": "cod",
}


def route(x):
    if len(x) > 60 or len(x) < 5:
        return ""
    score, intent = max(
        (SequenceMatcher(None, x, t).ratio(), v) for t, v in EXAMPLES.items()
    )
    return intent if score >= 0.79 else ""
