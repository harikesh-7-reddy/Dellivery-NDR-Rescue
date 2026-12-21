import requests, random, re, time, threading, hashlib
from collections import defaultdict, deque

BASE = "https://d2fx6o52qv8n2b.cloudfront.net"


class TMS:
    lock = threading.Lock()
    calls = defaultdict(deque)

    def __init__(self, key, reserve=None):
        self.reserve = reserve
        self.bucket = hashlib.sha256(key.encode()).hexdigest()
        self.key = key

    def request(self, method, path, body=None, idem=None):
        headers = {"Authorization": "Bearer " + self.key}
        if idem:
            headers["Idempotency-Key"] = idem
        for attempt in range(6):
            while True:
                if self.reserve:
                    wait = self.reserve(self.bucket)
                    if not wait:
                        break
                    time.sleep(wait)
                    continue
                with self.lock:
                    q = self.calls[self.bucket]
                    now = time.monotonic()
                    while q and now - q[0] >= 60:
                        q.popleft()
                    if len(q) < 30:
                        q.append(now)
                        break
                    wait = 60 - (now - q[0])
                time.sleep(max(0.05, wait))
            try:
                r = requests.request(
                    method,
                    BASE + path,
                    json=body,
                    headers=headers,
                    timeout=(6, 16),
                    allow_redirects=False,
                )
                if 300 <= r.status_code < 400:
                    raise RuntimeError("Unexpected TMS redirect")
                if r.status_code == 429:
                    delay = r.headers.get("Retry-After", "")
                    time.sleep(float(delay) if delay.isdigit() else 2**attempt)
                    continue
                if r.status_code < 500:
                    r.raise_for_status()
                    return r.json() if r.content else {}
            except (requests.Timeout, requests.ConnectionError):
                pass
            if attempt < 5:
                time.sleep(min(16, 2**attempt) + random.random() * 0.4)
        raise RuntimeError("TMS unavailable; retry safely")

    def events(self, awb=None):
        page = 1
        seen = set()
        while page:
            if page in seen:
                raise RuntimeError("TMS repeated page")
            seen.add(page)
            from urllib.parse import urlencode

            data = self.request(
                "GET",
                "/v1/ndr?"
                + urlencode(
                    {
                        "status": "open",
                        "page": page,
                        "per_page": 50,
                        **({"awb": awb} if awb else {}),
                    }
                ),
            )
            if isinstance(data, list):
                yield from data
                return
            rows = next(
                (
                    data[k]
                    for k in ("items", "events", "data", "ndrs", "results")
                    if isinstance(data.get(k), list)
                ),
                None,
            )
            if rows is None:
                raise RuntimeError("Malformed carrier page")
            yield from rows
            page = data.get("next_page")

    def check(self, pin):
        if not re.fullmatch(r"[1-9][0-9]{5}", pin):
            return False
        r = self.request("GET", "/v1/pincodes/" + pin)
        return r.get("valid", True) is True and r.get("serviceable") is True

    def write(self, awb, a, p, token):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", awb) or a not in (
            "reattempt",
            "address_update",
            "prepaid",
            "rto",
            "opt_out",
        ):
            raise ValueError("Invalid TMS action")
        endpoint = {
            "address_update": "address",
            "prepaid": "payment-mode",
            "opt_out": "opt-out",
        }.get(a, a)
        return self.request(
            "POST",
            f"/v1/shipments/{awb}/{endpoint}",
            p,
            hashlib.sha256(token.encode()).hexdigest(),
        )
