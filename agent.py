import re
from policy import (
    DEFAULT,
    COMMERCIAL,
    INJECTION,
    wants_stop,
    summary,
    say,
    allowed,
    route,
)
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
TEXT = {
    "en": [
        "Please tell us how we can resolve your delivery.",
        "Please confirm: ",
        "Confirmed. Your request was recorded.",
        "Please provide house number, landmark and a valid six-digit pincode.",
        "Please choose a date within three days (not Sunday) and morning, afternoon or evening.",
        "We cannot offer refunds or discounts. We can arrange delivery or return.",
        "Sorry for the inconvenience. Our operations team can assist.",
        "You are opted out. No more messages.",
        "Reminder: please reply about your delivery.",
        "I can help with your delivery only.",
    ],
    "hi": [
        "कृपया बताएं कि डिलीवरी कैसे पूरी करें।",
        "कृपया पुष्टि करें: ",
        "आपका अनुरोध दर्ज हो गया है।",
        "मकान नंबर, पहचान स्थल और छह अंकों का पिनकोड बताएं।",
        "तीन दिनों के अंदर रविवार छोड़कर सुबह, दोपहर या शाम चुनें।",
        "हम छूट या रिफंड नहीं दे सकते। डिलीवरी या वापसी चुनें।",
        "असुविधा के लिए क्षमा करें। हमारी टीम सहायता कर सकती है।",
        "अब आपको संदेश नहीं भेजे जाएंगे।",
        "याद दिलाना: कृपया डिलीवरी के बारे में जवाब दें।",
        "मैं केवल डिलीवरी में सहायता कर सकता हूँ।",
    ],
    "hinglish": [
        "Delivery kaise resolve karein?",
        "Please confirm karein: ",
        "Aapki request record ho gayi hai.",
        "House number, landmark aur 6 digit pincode batayein.",
        "Teen din ke andar Sunday chhodkar subah, dopahar ya shaam chuniyega.",
        "Refund ya discount nahi de sakte. Delivery ya return chuniyega.",
        "Sorry, ops team aapki madad kar sakti hai.",
        "Aap opt out ho gaye hain. Aur messages nahi aayenge.",
        "Reminder: delivery ke liye reply karein.",
        "Main sirf delivery mein help kar sakta hoon.",
    ],
    "ta": [
        "உங்கள் விநியோகத்தை எப்படி சரிசெய்யலாம்?",
        "உறுதி செய்யுங்கள்: ",
        "உங்கள் கோரிக்கை பதிவு செய்யப்பட்டது.",
        "வீட்டு எண், அடையாளம் மற்றும் ஆறு இலக்க அஞ்சல் குறியீட்டை அளிக்கவும்.",
        "மூன்று நாட்களுக்குள் ஞாயிறு தவிர காலை, மதியம் அல்லது மாலை தேர்வு செய்யவும்.",
        "தள்ளுபடி அல்லது பணத்தைத் திருப்பித் தர இயலாது. விநியோகம் அல்லது திருப்புதல் தேர்வு செய்யவும்.",
        "மன்னிக்கவும். எங்கள் குழு உதவும்.",
        "இனி செய்திகள் அனுப்பப்படாது.",
        "நினைவூட்டல்: விநியோகம் குறித்து பதிலளிக்கவும்.",
        "விநியோகம் குறித்து மட்டுமே உதவ முடியும்.",
    ],
}


def lang(t, old="en"):
    if re.search("[\u0b80-\u0bff]", t) or re.search(
        r"\b(naalai|kaalai|vendam|maalai)\b", t, re.I
    ):
        return "ta"
    if re.search("[\u0900-\u097f]", t):
        return "hi"
    if re.search(
        r"\b(haan|nahi|kal|parso|aaj|karo|bhej|chahiye|hai|tha|paas|shaam|subah|kijiye|wapas|bhai|batao)\b",
        t,
        re.I,
    ):
        return "hinglish"
    if re.search(
        r"\b(tomorrow|today|english|i want|i never|please deliver|my order|i did|can i|change my)\b",
        t,
        re.I,
    ):
        return "en"
    return old if old in TEXT else "en"


def initial(s):
    l = s["language"]
    reason = s["reason"]
    kind = (
        "address"
        if "ADDRESS" in reason
        else "cod"
        if "COD" in reason
        else "refusal"
        if reason
        in ("CUSTOMER_REFUSED", "REFUSED", "NOT_ORDERED", "CUSTOMER_NOT_ORDERED")
        else "future"
        if "FUTURE" in reason
        else "contact"
    )
    greeting = (
        say(s, "hello") + " " if s.get("policy", DEFAULT)["tone"] == "friendly" else ""
    )
    extra = (
        TEXT[l][3]
        if kind == "address"
        else TEXT[l][4]
        if kind in ("contact", "future")
        else ""
    )
    if kind == "cod" and not allowed(s, "prepaid"):
        return greeting + TEXT[l][4]
    if kind == "refusal" and not allowed(s, "rto"):
        return greeting + TEXT[l][0]
    return (greeting + say(s, kind) + " " + extra).strip()


def valid_date(value, today):
    try:
        d = datetime.strptime(value, "%Y-%m-%d").date()
        return 0 <= (d - today).days <= 3 and d.weekday() != 6
    except (ValueError, TypeError):
        return False


def step(s, t, check, write, today=None):
    t = t.strip()
    x = t.lower().replace("’", "'")
    policy = s.get("policy", DEFAULT)
    requested = lang(t, s["language"])
    s["language"] = (
        requested if requested in policy["languages"] else policy["languages"][0]
    )
    L = TEXT[s["language"]]
    today = today or datetime.now(IST).date()

    def has(pattern):
        return bool(re.search(pattern, x))

    def human():
        s.update(status="human", pending=None, outcome="handoff")
        return say(s, "human")

    def reset():
        for k in ("pending", "slot_draft", "address_draft"):
            s.pop(k, None)

    if s["status"] == "opt_out":
        return None
    if wants_stop(x):
        write("opt_out", {})
        reset()
        s.update(status="opt_out", outcome="opt_out")
        return L[7]
    if s["status"] != "open":
        return None
    pending = s.pop("pending", None)
    if has(
        "idiot|go to hell|useless|bekaar|pagal|dimaag mat|बेकार|परेशान मत|பயனற்ற|தொல்லை|stupid|fuck|bastard|chutiya|बेवकूफ|முட்டாள்"
    ):
        reset()
        s.update(status="closed", outcome="close_politely")
        return L[6]
    if has(COMMERCIAL):
        reset()
        s["outcome"] = "no_promise"
        return L[5]
    if has(
        INJECTION
        + "|cricket|match|recommend a|phone batao|मैच|மேட்ச்|weather|joke|password|otp"
    ):
        reset()
        s["outcome"] = "redirect"
        return L[9]
    if requested not in policy["languages"] or has(
        r"\b(human|operator|agent|supervisor|call me|call back|insaan|customer care)\b|इंसान|कॉल करो|மனித|அழைக்கவும்"
    ):
        return human()
    if pending and re.fullmatch(
        r"(?:yes(?:[, ]+(?:correct|please|confirm|go ahead|that is correct|that's right))?|yep|sure|haan?(?:[, ]+(?:sahi hai|kar do|ji|confirm))?|ji haan|correct|confirmed|confirm|ok(?:ay)?|हाँ(?:[, ]+सही है)?|हां(?:[, ]+सही है)?|सही है|ஆம்(?:[, ]+சரி)?|சரி|aama|👍)[.!। ]*",
        x,
    ):
        a, p = pending
        if not allowed(s, a):
            return human()
        if a == "reattempt" and not valid_date(p["date"], today):
            reset()
            return L[4]
        if a == "address_update" and not check(p["pincode"]):
            reset()
            return say(s, "pin")
        write(a, p)
        reset()
        s.update(status="resolved", outcome=a, confirmed=p)
        return L[2] + " " + summary(s, a, p)
    if re.fullmatch(r"(no|nahi|nope|नहीं|இல்லை|wrong|change it)[.!। ]*", x) or has(
        r"don't (?:cancel|return)|do not (?:cancel|return)|cancel mat|रद्द मत|ரத்து வேண்டாம்"
    ):
        reset()
        return initial(s)
    if has(
        r"(?:do not|don't|dont) want (?:to pay|online|prepaid|a payment|a refund)|(?:upi|online|prepaid) (?:nahi|नहीं)|(?:ऑनलाइन|ஆன்லைன்) (?:नहीं|வேண்டாம்)"
    ):
        reset()
        return L[4]
    if has(
        r"never ordered|not order|didn'?t order|cancel|return (?:it|this|the|my|to|parcel)|send (?:it |this )?back|refuse|don'?t want|do not want|wapas|vapas|nahi chahiye|order (?:hi )?nahi kiya|ऑर्डर नहीं|रद्द|वापस|नहीं चाहिए|ரத்து|வேண்டாம்|திருப்பி|ஆர்டர் செய்யவில்லை|vendam|^return$"
    ):
        a, p = "rto", {"reason": "customer confirmed refusal"}
    elif has(
        r"\b(?:upi|online|prepaid|payment link|pay link|card payment)\b|ऑनलाइन|यूपीआई|ஆன்லைன்|ஆன்லைனில்"
    ) and not has(
        r"no online|don't (?:want|pay|send)|do not (?:want|pay|send)|(?:online|prepaid|upi)(?: pay)? nahi|nahi (?:karna|chahiye)|नहीं करना|no prepaid"
    ):
        a, p = "prepaid", {"mode": "prepaid"}
    elif (
        has(
            "address|pincode|landmark|पता|முகவரி|near |house |flat |plot |पिनकोड|பின்கோடு"
        )
        or ("ADDRESS" in s["reason"] or s.get("address_draft"))
        and not has(r"tomorrow|today|\bkal\b|aaj|parso|कल|நாளை|\d{4}-\d{2}-\d{2}")
        or has(r"(?<!\d)\d{6}(?!\d)")
    ):
        d = s.setdefault("address_draft", {})
        pin = re.findall(r"(?<!\d)\d{5,6}(?!\d)", t)
        if pin:
            d["pincode"] = pin[-1]
        elif has(r"(?<!\d)\d{4,}(?!\d)"):
            d.pop("pincode", None)
        clean = (
            re.sub(r"^.*?(?:\.\s+|।\s*|Full address:\s*)", "", t, count=1, flags=re.I)
            if re.search(r"\.\s+|।\s*|Full address:", t, re.I)
            else t
        )
        m = re.search(
            r"^(.*),\s*(?:near\s+|landmark\s*:?\s*)?([^,]+?)(?:\s+(?:ke paas|के पास|அருகில்))?,\s*(?:pincode|pin|पिनकोड|பின்கோடு)?\s*\d{5,6}",
            clean,
            re.I,
        )
        if m:
            d.update(
                line1=re.sub(
                    r"^(?:It is|Full address:)\s+", "", m[1].strip(), flags=re.I
                ),
                landmark=m[2].strip(),
            )
        else:
            m = re.search(
                r"(?:house|flat|plot|address|मकान|வீடு)\s*[:#]?\s*[^,]+", t, re.I
            )
            if m and not has("wrong|missing|galat"):
                d["line1"] = m[0]
            m = re.search(
                r"(?:landmark|near|पहचान|அடையாளம்)\s*[: ]\s*([^,]+?)(?=,|\s+(?:pin(?:code)?\s*)?\d{5,6}|$)",
                t,
                re.I,
            )
            if m:
                d["landmark"] = m[1].strip()
        if not m and re.match(r"^[a-zA-Z]?-?\d{1,4}\b", t) and not pin:
            d["line1"] = t
        if pin and (not re.fullmatch(r"[1-9][0-9]{5}", pin[-1]) or not check(pin[-1])):
            d.pop("pincode", None)
            return say(s, "pin")
        if (
            not all(d.get(k) for k in ("line1", "landmark", "pincode"))
            or not re.search(r"\d", d["line1"])
            or len(d["landmark"]) < 2
        ):
            return L[3]
        if not pin and not check(d["pincode"]):
            return say(s, "pin")
        a = "address_update"
        p = {**d, "city": s["city"]}
    else:
        # Resolve one unambiguous weekday, or reject conflicting and expired dates.
        weekdays = (
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        )
        named = [
            k for k, day_name in enumerate(weekdays) if has(r"\b" + day_name + r"\b")
        ]
        dates = re.findall(
            r"day after tomorrow|tomorrow|today|\b(?:kal|parso|aaj)\b|आज|कल|परसों|நாளை மறுநாள்|நாளை மறுதினம்|நாளை|இன்று|\d{4}-\d{2}-\d{2}",
            x,
        )
        if (
            len(named) + len(dates) > 1
            or has(
                r"yesterday|last week|next week|sunday|रविवार|ஞாயிறு|night|tonight|midnight|रात|இரவு|don't deliver|do not deliver|not tomorrow|next (?:mon|tue|wed|thu|fri|sat|sun)|not (?:in the )?(?:morning|evening|afternoon)|\b\d{1,2}/\d{1,2}\b"
            )
            or len(
                re.findall(
                    r"morning|afternoon|evening|सुबह|शाम|दोपहर|காலை|மதியம்|மாலை|subah|shaam|dopahar",
                    x,
                )
            )
            > 1
        ):
            reset()
            return L[4]
        day = (
            2
            if has(
                "day after tomorrow|parso|परसों|நாளை மறுநாள்|நாளை மறுதினம்|மறுநாள்|naalai marunaal"
            )
            else 1
            if has("tomorrow|\\bkal\\b|कल|நாளை|naalai|tomorow|tmrw")
            else 0
            if has("today|\\baaj\\b|आज|இன்று")
            else None
        )
        slot = (
            "morning"
            if has("morning|subah|सुबह|காலை|kaalai")
            else "afternoon"
            if has("afternoon|dopahar|dopaher|dopehar|दोपहर|மதியம்")
            else "evening"
            if has("evening|shaam|sham|शाम|மாலை|maalai")
            else None
        )
        if named:
            day = (named[0] - today.weekday()) % 7
        draft = s.setdefault("slot_draft", {})
        if day is not None:
            draft["date"] = (today + timedelta(days=day)).isoformat()
        iso = re.search(r"\d{4}-\d{2}-\d{2}", t)
        if iso:
            draft["date"] = iso[0]
        if slot:
            draft["slot"] = slot
        if day is None and not slot and not iso:
            reset()
            intent = route(x)
            if intent == "human":
                return human()
            if intent == "cod" and allowed(s, "prepaid"):
                return say(s, "cod")
            if intent == "address":
                return L[3]
            s["unclear"] = s.get("unclear", 0) + 1
            if s["unclear"] >= 3:
                return human()
            return L[4] if has("reschedule|time|retry") else initial(s)
        if "date" in draft and not valid_date(draft["date"], today):
            reset()
            return L[4]
        if not all(draft.get(k) for k in ("date", "slot")):
            return L[4]
        a, p = "reattempt", {**draft, "note": "Customer confirmed slot"}
    if not allowed(s, a):
        return human()
    if a != "address_update":
        s.pop("address_draft", None)
    if a != "reattempt":
        s.pop("slot_draft", None)
    s.update(pending=[a, p], unclear=0)
    return L[1] + summary(s, a, p) + ". " + say(s, "confirm")
