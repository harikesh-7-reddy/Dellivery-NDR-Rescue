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
    "te": [
        "డెలివరీలో ఎలా సహాయపడాలి?",
        "దయచేసి నిర్ధారించండి. ",
        "మీ అభ్యర్థన నమోదైంది.",
        "ఇంటి నంబర్, దగ్గరలో ఉన్న గుర్తు, ఆరు అంకెల పిన్‌కోడ్ చెప్పండి.",
        "ఇవాళ నుంచి మూడు రోజులలో ఆదివారం మినహా ఉదయం, మధ్యాహ్నం లేదా సాయంత్రం ఎంచుకోండి.",
        "రీఫండ్ లేదా తగ్గింపు ఇవ్వలేము. డెలివరీ లేదా రిటర్న్ గురించి సహాయపడతాం.",
        "అసౌకర్యానికి క్షమించండి. మా బృందం సహాయం చేయగలదు.",
        "ఇకపై మీకు సందేశాలు పంపము.",
        "గుర్తు చేస్తున్నాం. డెలివరీ గురించి దయచేసి సమాధానం ఇవ్వండి.",
        "డెలివరీ గురించి మాత్రమే సహాయం చేయగలను.",
    ],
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


# The same vocabulary drives intent routing and extraction, including split replies.
DAYS = {
    3: r"\bin (?:3|three) days\b|तीन दिन बाद|மூன்று நாட்கள் கழித்து|మూడు రోజుల తర్వాత",
    2: (r"\b(?:day after tomorrow|in (?:two|2) days|ellundi|parso|naalai marunaal)\b"
        r"|ఎల్లుండి|परसों|நாளை மறுநாள்|நாளை மறுதினம்|மறுநாள்"),
    1: r"\b(?:tomorrow|kal|naalai|repu)\b|कल|நாளை|రేపు",
    0: r"\b(?:today|aaj|ivala)\b|आज|இன்று|ఇవాళ|ఈ రోజు",
}
SLOTS = {
    "morning": r"\b(?:morning|subah|kaalai|udayam)\b|सुबह|காலை|ఉదయం",
    "afternoon": r"\b(?:afternoon|dopahar|dopaher|dopehar|mathiyam|madhyanam)\b|दोपहर|மதியம்|మధ్యాహ్నం",
    "evening": r"\b(?:evening|shaam|sham|maalai|saayantram)\b|शाम|மாலை|సాయంత్రం",
}
# Consume longer phrases first so "day after tomorrow" counts as one choice.
DAY_TOKEN = re.compile("|".join(f"(?P<day{k}>{v})" for k, v in DAYS.items()))
CLOCK = re.compile(r"\b(1[0-2]|[1-9])(?::[0-5]\d)?\s*(am|pm)\b")
LANGUAGE_ONLY = re.compile(
    r"(?:(?:reply in|switch to|speak|please) )?"
    r"(?:english|hinglish|hindi|tamil|telugu)(?: please| mein| la)?"
    r"|हिंदी में|हिन्दी में|తెలుగులో(?: చెప్పండి| మాట్లాడండి)?|தமிழில்(?: சொல்லுங்கள்)?"
)


def schedule_parts(x):
    days = [int(m.lastgroup[3:]) for m in DAY_TOKEN.finditer(x)]
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", x)
    slots = {slot for slot, pattern in SLOTS.items() if re.search(pattern, x)}
    clocks = CLOCK.findall(x)
    invalid = len(clocks) > 1
    for hour, period in clocks:
        clock = int(hour) % 12 + 12 * (period == "pm")
        if clock < 6 or clock >= 22:
            invalid = True
        slots.add("morning" if clock < 12 else "afternoon" if clock < 17 else "evening")
    return days, dates, slots, invalid or len(slots) > 1


def lang(t, old="en"):
    if re.search(
        r"[ఀ-౿]|\b(repu|ellundi|ivala|saayantram|udayam|madhyanam|telugu|cheyandi)\b", t, re.I
    ):
        return "te"
    if re.search(r"\b(tamil|tamil la)\b", t, re.I):
        return "ta"
    if re.search(r"\b(hindi|hindi mein)\b", t, re.I):
        return "hi"
    if re.search(r"\bhinglish\b", t, re.I):
        return "hinglish"
    if re.search("[\u0b80-\u0bff]", t) or re.search(
        r"\b(naalai|kaalai|vendam|maalai|mathiyam)\b", t, re.I
    ):
        return "ta"
    if re.search("[\u0900-\u097f]", t):
        return "hi"
    if re.search(
        r"\b(haan|nahi|kal|parso|aaj|karo|bhej|chahiye|hai|tha|paas|shaam|subah|dopahar|kijiye|wapas|bhai|batao)\b",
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
    """Prefer focused clarifications over replaying the same prompt."""
    answer = _decide(s, t, check, write, today)
    if answer and answer == s.get("last_prompt") and s["status"] == "open":
        if s.get("pending"):
            a, p = s["pending"]
            answer = summary(s, a, p) + ". " + say(s, "confirm")
        else:
            answer = say(s, "retry") + " " + answer
    if answer:
        s["last_prompt"] = answer
    return answer


def _decide(s, t, check, write, today=None):
    t = t.strip()
    x = " ".join(t.lower().replace("’", "'").split())
    substitutions = {
        r"\b(tmrw|tmrwz|tmr|tomorow|tommorow|tommorrow|tmrw|tomrw|tomoro)\b": "tomorrow",
        r"\b(mrng|mornin|morng|mornng)\b": "morning",
        r"\b(eve|evng|evning|evnin|evnng)\b": "evening",
        r"\b(aftn|noon|aftrnoon)\b": "afternoon",
        r"\b(adress|addres|addr)\b": "address",
        r"\b(pre[ -]?paid|prepay)\b": "prepaid",
        r"\b(dont|don t)\b": "don't",
        r"\b(pls|plz)\b": "please",
        r"\b(cncl|cancell)\b": "cancel",
        r"\b(nhi|nahin)\b": "nahi",
    }
    for pattern, replacement in substitutions.items():
        x = re.sub(pattern, replacement, x)
    policy = s.get("policy", DEFAULT)
    requested = lang(x, s["language"])
    # Detect the script before converting native decimal digits for the carrier.
    t = re.sub(r"\d", lambda m: str(int(m[0])), t)
    x = re.sub(r"\d", lambda m: str(int(m[0])), x)
    s["language"] = (
        requested if requested in policy["languages"] else policy["languages"][0]
    )
    L = TEXT[s["language"]]
    today = today or datetime.now(IST).date()

    def has(pattern):
        return bool(re.search(pattern, x))

    def dates_allowed():
        options = [today + timedelta(days=i) for i in range(4)]
        return (
            say(s, "which_day")
            + " · "
            + ", ".join(d.isoformat() for d in options if d.weekday() != 6)
        )

    def invalid_day():
        s.pop("slot_draft", None)
        return L[4] + " " + dates_allowed()

    def human():
        s.update(status="human", pending=None, outcome="handoff", escalated=True)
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
        + "|cricket|match|recommend a|phone batao|मैच|மேட்ச்|weather|joke|password|otp|football|president|capital of|pizza|movie|how old|who are you|poem|मौसम|சினிமா|వాతావరణం"
    ):
        reset()
        s["outcome"] = "redirect"
        return L[9]
    if requested not in policy["languages"] or has(
        r"\b(human|operator|agent|supervisor|call me|call back|insaan|customer care|person|real someone|representative|executive|talk to someone|speak to someone|kisi se baat|support team)\b|इंसान|कॉल करो|बात कर|प्रतिनिधि|மனித|அழைக்கவும்|பேச வேண்டும்|ஊழியர்|మనిషి|మాట్లాడాలి|ఫోన్ చేయండి"
    ):
        return human()
    if LANGUAGE_ONLY.fullmatch(x.rstrip(".!।?")):
        if pending:
            s["pending"] = pending
            return L[1] + summary(s, *pending) + ". " + say(s, "confirm")
        return initial(s)
    if pending and re.fullmatch(
        r"(?:yes(?:[, ]+(?:correct|please|confirm(?: it)?|book it|go ahead|that is correct|that's right))?|yep|sure|go ahead|please confirm|yes please confirm|book it|sounds good|that works|bilkul|haan?(?:[, ]+(?:sahi hai|kar do|ji|confirm))?|ji haan|correct|confirmed|confirm|ok(?:ay)?|हाँ(?:[, ]+सही है)?|हां(?:[, ]+सही है)?|सही है|ஆம்(?:[, ]+சரி)?|சரி|ஆமாம்|aama|అవును|సరే|avunu|ठीक है|जी हाँ|कर दो|👍)[.!। ]*",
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
    if has(
        r"wapas mat|vapas mat|वापस मत|திருப்பி அனுப்ப வேண்டாம்|వెనక్కి పంప(?:వద్దు|ొద్దు)|రద్దు చేయవద్దు|"
        r"don't (?:want to )?(?:cancel|return|send it back)|do not (?:want to )?(?:cancel|return)|not (?:a )?cancel|cancel (?:nahi|mat)|रद्द नहीं|ரத்து செய்ய வேண்டாம்|రద్దు వద్దు"
    ):
        reset()
        return say(s, "keep")
    days, dates, slots, ambiguous = schedule_parts(x)
    time_hint = bool(slots)
    schedule = bool(days or dates or slots)
    if has(r"\bcancel (?:the |my )?(?:delivery )?(?:slot|time|appointment)\b"):
        reset()
        return dates_allowed()
    # "I was not home, kal shaam" describes a missed attempt, not a refusal.
    timing_request = re.sub(
        r"\b(?:was|were) not (?:at )?home\b|\bnahi (?:tha|thi|the)\b|नहीं (?:था|थी|थे)",
        "", x,
    )
    if schedule and re.search(
        r"\b(?:not|nahi|mat)\b|नहीं|मत आ|வேண்டாம்|வராதீர்கள்|వద్దు|కాదు|రావద్దు",
        timing_request,
    ):
        reset()
        return dates_allowed()
    if has(
        r"not tomorrow|kal nahi|कल नहीं|நாளை வேண்டாம்|రేపు వద్దు|next week|agle hafte|अगले हफ्ते|அடுத்த வாரம்|వచ్చే వారం|sunday|रविवार|ஞாயிறு|ఆదివారం"
    ):
        return invalid_day()
    if (
        pending
        and has(
            r"^no\b|^नहीं|^இல்லை|^కాదు|^nahi\b|not sure|maybe|perhaps|let me think|पक्का नहीं|தெரியவில்லை|తెలియదు"
        )
        and not has(
            "instead|rather|actually|but|दोपहर|शाम|காலை|மாலை|morning|afternoon|evening"
        )
    ):
        reset()
        return say(s, "unsure")
    if re.fullmatch(r"(no|nahi|nope|नहीं|இல்லை|కాదు|wrong|change it)[.!। ]*", x) or has(
        r"don't (?:cancel|return)|do not (?:cancel|return)|cancel mat|रद्द मत|ரத்து வேண்டாம்"
    ):
        reset()
        return initial(s)
    if has(
        r"(?:do not|don't) (?:send|want|need)(?: me)? (?:a |the |any )?(?:payment|upi|pay|prepaid) link"
        r"|(?:payment link|upi link|पेमेंट लिंक) (?:mat|मत)|(?:ఆన్లైన్|ఆన్‌లైన్|యూపీఐ) వద్దు|"
        r"(?:do not|don't|dont) want (?:to pay|online|prepaid|a payment|a refund)|(?:upi|online|prepaid) (?:nahi|नहीं)|(?:ऑनलाइन|ஆன்லைன்) (?:नहीं|வேண்டாம்)"
    ):
        reset()
        return L[4]
    online = has(
        r"\b(?:upi|online|prepaid|payment link)\b|ऑनलाइन|ஆன்லைன்|ஆன்லைனில்|ఆన్‌లైన్|ఆన్లైన్"
    )
    refusal = has(r"\bcancel\b|return it|never ordered|रद्द|ரத்து|రద్దు")
    if (online and (schedule or refusal or has("change.*address"))) or (
        refusal and schedule and not has(r"cancel (?:the )?slot")
    ):
        reset()
        return say(s, "clarify")
    if (
        not online
        and not time_hint
        and has(
            r"cash (?:nahi|problem|isn.t|not)|no cash|(?:don't|do not|didn't|won't) have (?:any )?cash|short of cash|नकद नहीं|पैसे नहीं|पैसा नहीं|பணம் இல்லை|காசு இல்லை|నగదు లేదు|డబ్బు లేదు"
        )
    ):
        return (
            say(s, "cod")
            if allowed(s, "prepaid")
            else L[4]
            if allowed(s, "reattempt")
            else human()
        )
    if not time_hint and has(
        "frustrat|fed up|annoyed|waited all day|परेशान हूँ|எரிச்சல்|విసుగు"
    ):
        return say(s, "sorry")
    if has(
        r"(?:pincode|pin code|pin) (?:is )?(?:incorrect|wrong|galat)|पिनकोड गलत|பின்கோடு தவறு|పిన్ తప్పు"
    ) and not re.search(r"\d{6}", t):
        s.setdefault("address_draft", {}).pop("pincode", None)
        return say(s, "pincode")
    if has(
        r"never ordered|not order|didn'?t order|cancel|return (?:it|this|the|my|to|parcel)|send (?:it |this )?back|refuse|don'?t want|do not want|wapas|vapas|nahi chahiye|order (?:hi )?nahi kiya|ऑर्डर नहीं|रद्द|वापस|नहीं चाहिए|ரத்து|வேண்டாம்|திருப்பி|ஆர்டர் செய்யவில்லை|ఆర్డర్ చేయలేదు|నేను ఆర్డర్ చేయలేదు|రద్దు|వెనక్కి|వద్దు|vendam|^return$"
    ):
        a, p = "rto", {"reason": "customer confirmed refusal"}
    elif has(
        r"\b(?:upi|online|prepaid|payment link|pay link|card payment)\b|ऑनलाइन|यूपीआई|ஆன்லைன்|ஆன்லைனில்|ఆన్‌లైన్|ఆన్లైన్|యూపీఐ"
    ) and not has(
        r"no online|don't (?:want|pay|send)|do not (?:want|pay|send)|(?:online|prepaid|upi)(?: pay)? nahi|nahi (?:karna|chahiye)|नहीं करना|no prepaid"
    ):
        a, p = "prepaid", {"mode": "prepaid"}
    elif (
        has(
            "address|pincode|landmark|पता|முகவரி|near |house |flat |plot |पिनकोड|பின்கோடு|చిరునామా|పిన్‌కోడ్|moved house|shifted to"
        )
        or ("ADDRESS" in s["reason"] or "address_draft" in s)
        and not schedule
        or has(r"(?<!\d)\d{6}(?!\d)")
    ):
        d = s.setdefault("address_draft", {})
        pin = re.findall(r"(?<!\d)\d{5,6}(?!\d)", t)
        if len(set(pin)) > 1:
            d.pop("pincode", None)
            return say(s, "pincode")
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
            r"^(.*),\s*(?:near\s+|landmark\s*:?\s*)?([^,]+?)(?:\s+(?:ke paas|के पास|அருகில்))?,\s*(?:pincode|pin|पिनकोड|பின்கோடு|పిన్‌కోడ్)?\s*\d{5,6}",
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
                r"(?:house|flat|plot|address|मकान|வீடு|ఇంటి|door)\s*[:#]?\s*[^,]+",
                t,
                re.I,
            )
            if m and re.search(r"\d", m[0]) and not has("wrong|missing|galat"):
                d["line1"] = m[0]
            m = re.search(
                r"(?:landmark|near|beside|opposite|पहचान|पास|அடையாளம்|గుర్తు|దగ్గర)\s*[: ]\s*([^,]+?)(?=,|\s+(?:pin(?:code)?\s*)?\d{5,6}|$)",
                t,
                re.I,
            )
            if m:
                d["landmark"] = m[1].strip()
        if (
            d.get("line1")
            and s.get("last_prompt") == say(s, "landmark")
            and not d.get("landmark")
            and not m
            and not pin
            and len(t) > 2
            and not has(
                r"address|wrong|pincode|house|flat|plot|^\d|^yes|^no|^(?:ok|sure)$"
            )
        ):
            d["landmark"] = t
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
            if not d:
                return L[3]
            if not d.get("line1") or not re.search(r"\d", d["line1"]):
                return say(s, "house")
            return say(s, "landmark" if len(d.get("landmark", "")) < 2 else "pincode")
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
        if (
            ambiguous
            or len(named) + len(days) + len(dates) > 1
            or has(
                r"yesterday|last week|next week|sunday|रविवार|ஞாயிறு|night|tonight|midnight|रात|இரவு|రాత్రి|don't deliver|do not deliver|not tomorrow|next (?:mon|tue|wed|thu|fri|sat|sun)|not (?:in the )?(?:morning|evening|afternoon)|\b\d{1,2}/\d{1,2}\b"
            )
        ):
            return invalid_day()
        day = days[0] if days else None
        slot = next(iter(slots), None)
        if named:
            day = (named[0] - today.weekday()) % 7
        draft = s.setdefault("slot_draft", {})
        if day is not None:
            draft["date"] = (today + timedelta(days=day)).isoformat()
        if dates:
            draft["date"] = dates[0]
        if slot:
            draft["slot"] = slot
        if day is None and not slot and not dates:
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
            if pending:
                return say(s, "unsure")
            if has("reschedule|time|retry|deliver again|try again"):
                return dates_allowed()
            return L[9] if s["unclear"] == 1 else say(s, "retry")
        if "date" in draft and not valid_date(draft["date"], today):
            return invalid_day()
        if not all(draft.get(k) for k in ("date", "slot")):
            if draft.get("date"):
                return (
                    say(s, "which_slot")
                    + " "
                    + draft["date"]
                    + " · "
                    + " / ".join(say(s, k) for k in ("morning", "afternoon", "evening"))
                )
            return dates_allowed()
        a, p = "reattempt", {**draft, "note": "Customer confirmed slot"}
    if not allowed(s, a):
        return human()
    if a != "address_update":
        s.pop("address_draft", None)
    if a != "reattempt":
        s.pop("slot_draft", None)
    s.update(pending=[a, p], unclear=0)
    return L[1] + summary(s, a, p) + ". " + say(s, "confirm")
