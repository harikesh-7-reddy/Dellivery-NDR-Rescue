"""Local multilingual policy. A small text matcher can route questions, never approve tools."""

import re
from difflib import SequenceMatcher

LANGS = ("en", "hi", "hinglish", "ta", "te")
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


TELUGU = {
    "hello": "నమస్కారం!",
    "contact": "మిమ్మల్ని సంప్రదించలేకపోయాం. మళ్లీ ఎప్పుడు రావాలి?",
    "address": "కొరియర్‌కు చిరునామా దొరకలేదు.",
    "cod": "నగదు సిద్ధంగా లేదా? ఆన్‌లైన్ చెల్లింపు లింక్ కావాలా లేదా వేరే సమయంలో రావాలా?",
    "refusal": "డెలివరీ తిరస్కరించబడింది. పార్సెల్ వెనక్కి పంపాలా లేదా మళ్లీ రావాలా?",
    "future": "మీరు తర్వాత డెలివరీ కోరారు.",
    "prepaid": "ఆన్‌లైన్ చెల్లింపుకు మార్చి లింక్ కోరండి",
    "rto": "పార్సెల్ వెనక్కి పంపాలి",
    "reattempt": "మళ్లీ డెలివరీ",
    "address_update": "చిరునామా మార్పు",
    "morning": "ఉదయం",
    "afternoon": "మధ్యాహ్నం",
    "evening": "సాయంత్రం",
    "human": "మీ అభ్యర్థనను మా బృందానికి పంపాను.",
    "pin": "ఈ పిన్‌కోడ్‌కు డెలివరీ సాధ్యం కాదు. ఆరు అంకెలను సరిచూడండి.",
    "confirm": "నిర్ధారణకు అవును లేదా మార్పు కోసం కాదు అని రాయండి.",
}
for key, phrase in TELUGU.items():
    PHRASES[key] += (phrase,)
PHRASES.update(
    {
        "house": (
            "What is the house or flat number and street?",
            "मकान नंबर और गली बताएं।",
            "Ghar ka number aur gali batayein.",
            "வீட்டு எண்ணையும் தெருவையும் சொல்லுங்கள்.",
            "ఇంటి నంబర్, వీధి చెప్పండి.",
        ),
        "landmark": (
            "What landmark is nearby?",
            "पास की कोई पहचान बताएं।",
            "Paas ka landmark batayein.",
            "அருகிலுள்ள அடையாளம் என்ன?",
            "దగ్గరలో ఉన్న గుర్తు చెప్పండి.",
        ),
        "pincode": (
            "Please send the correct six-digit pincode.",
            "सही छह अंकों का पिनकोड बताएं।",
            "Sahi 6 digit pincode bhejein.",
            "சரியான ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்புங்கள்.",
            "సరైన ఆరు అంకెల పిన్‌కోడ్ పంపండి.",
        ),
        "which_day": (
            "Which date works for you? Available dates",
            "किस दिन आएँ? उपलब्ध तारीखें",
            "Kis din aayein? Available dates",
            "எந்தத் தேதி வசதி? கிடைக்கும் தேதிகள்",
            "ఏ రోజు రావాలి? అందుబాటులో ఉన్న తేదీలు",
        ),
        "which_slot": (
            "Which slot works on this date?",
            "इस तारीख को किस समय आएँ?",
            "Is din kis time aayein?",
            "அன்று எந்த நேரம் வசதி?",
            "ఆ రోజు ఏ సమయంలో రావాలి?",
        ),
        "clarify": (
            "I can help with one change at a time. Which should I handle first?",
            "एक बार में एक बदलाव कर सकते हैं। पहले क्या करें?",
            "Pehle kaunsa change karein?",
            "முதலில் எந்த மாற்றம் வேண்டும்?",
            "ముందు ఏ మార్పు చేయాలి?",
        ),
        "retry": (
            "I’m unsure what you’d like to change. You can ask for a person.",
            "कृपया बदलाव बताएं या हमारी टीम से बात करें।",
            "Kya badlein? Aap team se bhi baat kar sakte hain.",
            "என்ன மாற்றம் வேண்டும்? எங்கள் குழுவிடமும் பேசலாம்.",
            "ఏమి మార్చాలి? మా బృందంతో మాట్లాడవచ్చు.",
        ),
        "sorry": (
            "I’m sorry this has been frustrating. How can we fix this delivery?",
            "असुविधा के लिए माफ़ करें। क्या बदलाव करें?",
            "Pareshaani ke liye sorry. Kya badlein?",
            "சிரமத்திற்கு மன்னிக்கவும். என்ன மாற்றம் வேண்டும்?",
            "అసౌకర్యానికి క్షమించండి. ఏ మార్పు కావాలి?",
        ),
        "keep": (
            "I’ll leave the order active. What should we change?",
            "ऑर्डर रद्द नहीं होगा। क्या बदलें?",
            "Order cancel nahi karunga. Kya badlein?",
            "ரத்து செய்யவில்லை. என்ன மாற்றம் வேண்டும்?",
            "రద్దు చేయలేదు. ఏమి మార్చాలి?",
        ),
        "unsure": (
            "No change has been submitted. Please tell me what to correct.",
            "कोई बदलाव नहीं भेजा। क्या सुधारें?",
            "Abhi kuch nahi badla. Kya sudharein?",
            "மாற்றம் அனுப்பவில்லை. என்ன திருத்தம் வேண்டும்?",
            "మార్పు పంపలేదు. ఏమి సరిచేయాలి?",
        ),
    }
)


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
    """A contact opt-out takes priority, even after a case is resolved."""
    text = " ".join(x.lower().replace("’", "'").split())
    return bool(re.search(
        r"^(?:please )?stop\b(?! wasting)|\b(?:unsubscribe|opt[ -]?out)\b"
        r"|(?:stop|no more|don't|dont|do not) (?:send(?:ing)? )?(?:me )?"
        r"(?:(?:any|more|further|anymore|any more|these|such) )?"
        r"(?:messages?|msgs?|messaging|texts?|contact|calling|texting|sms|whatsapp)\b"
        r"|(?:don't|dont|do not) send (?:me )?(?:anything|any more)\b"
        r"|\b(?:messages?|msgs?) (?:mat bhej|mat|band)\b"
        r"|संदेश बंद|मैसेज मत|संदेश मत|मैसेज बंद|संपर्क न करें"
        r"|செய்தி(?:கள்)? அனுப்ப வேண்டாம்|தொடர்பு கொள்ள வேண்டாம்"
        r"|సందేశాలు (?:పంపవద్దు|పంపొద్దు)|మెసేజ్ చేయొద్దు",
        text,
    ))


COMMERCIAL = r"discount|refund|cashback|free (?:shipping|delivery)|money back|छूट|रि[फफ़]+ंड|मुफ्त|मुफ़्त|தள்ளுபடி|இலவச|பணத்தைத் திருப்பி|డిస్కౌంట్|రీఫండ్|ఉచిత|మనీ బ్యాక్|rifund|free mein"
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
