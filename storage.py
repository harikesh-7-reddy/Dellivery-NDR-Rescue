"""One SQLite file, short transactions, encrypted conversations and recoverable TMS work."""

import os, sqlite3, hashlib, hmac, base64, json, time, secrets, threading
from pathlib import Path
from contextlib import contextmanager
from cryptography.fernet import Fernet

_lock = threading.Lock()
_stores = {}


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def phone_key(phone, awb):
    digits = "".join(c for c in str(phone or "") if c.isdigit())
    return digits[-10:] if len(digits) >= 10 else "awb:" + awb


class Store:
    def __init__(self, path):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        secret = os.getenv("APP_SECRET")
        if not secret:
            f = Path(path + ".key")
            if not f.exists():
                with os.fdopen(
                    os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
                ) as stream:
                    stream.write(secrets.token_urlsafe(44))
            secret = f.read_text().strip()
        if len(secret) < 32:
            raise RuntimeError("APP_SECRET must have at least 32 characters")
        self.key = hashlib.sha256(secret.encode()).digest()
        self.cipher = Fernet(base64.urlsafe_b64encode(self.key))
        self.migrate()

    def mac(self, x):
        return hmac.new(self.key, x.encode(), "sha256").hexdigest()

    def enc(self, x):
        return self.cipher.encrypt(json.dumps(x, ensure_ascii=False).encode()).decode()

    def dec(self, x):
        return json.loads(self.cipher.decrypt(x.encode()))

    @contextmanager
    def db(self):
        c = sqlite3.connect(self.path, timeout=20)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    def migrate(self):
        with self.db() as c:
            version = c.execute("PRAGMA user_version").fetchone()[0]
            if version > 2:
                raise RuntimeError("Newer database version detected")
            tables = c.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='cases'"
            ).fetchone()
            if version < 2 and tables:
                # Consistent online copy includes committed pages in the WAL.
                backup = Path(self.path + ".pre-v2-" + str(time.time_ns()) + ".sqlite")
                target = sqlite3.connect(backup)
                try:
                    c.backup(target)
                    if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                        raise RuntimeError("Database backup verification failed")
                finally:
                    target.close()
                os.chmod(backup, 0o600)
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA secure_delete=ON")
            cols = {r["name"] for r in c.execute("PRAGMA table_info(cases)")}
            sql = Path(__file__).with_name("migrations").joinpath("001.sql").read_text()
            sql += (
                Path(__file__).with_name("migrations").joinpath("002.sql").read_text()
            )
            c.executescript(
                "BEGIN IMMEDIATE;\n"
                + (
                    "ALTER TABLE cases RENAME TO legacy;\n"
                    if cols and "ndr" not in cols
                    else ""
                )
                + sql
            )
            prior = c.execute(
                "SELECT value FROM metadata WHERE name='key_check'"
            ).fetchone()
            if prior and prior[0] != self.mac("check"):
                raise RuntimeError("Restore original APP_SECRET")
            c.execute(
                "INSERT OR IGNORE INTO metadata VALUES('key_check',?)",
                (self.mac("check"),),
            )
            if cols and "ndr" not in cols:
                for row in c.execute("SELECT state,messages FROM legacy"):
                    s, m = json.loads(row[0]), json.loads(row[1])
                    s["ndr"] = "legacy:" + s["awb"]
                    s.setdefault("source", "demo" if s.get("demo") else "poll")
                    self.save(s, m, c)
                c.execute("DROP TABLE legacy")
            if version < 2 and "ndr" in cols:
                for row in c.execute("SELECT state, messages FROM cases").fetchall():
                    self.save(self.dec(row[0]), self.dec(row[1]), c)
            c.execute("PRAGMA user_version=2")

    def save(self, s, m, c=None):
        if c is None:
            with self.db() as conn:
                return self.save(s, m, conn)
        summary = {
            k: s[k]
            for k in (
                "id",
                "awb",
                "brand",
                "reason",
                "language",
                "status",
                "outcome",
                "created",
                "resolved_at",
                "rescue_recorded",
                "demo",
                "source",
                "attempted_at",
                "voice",
                "contacted_at",
                "sync_error",
                "ndr",
            )
            if k in s
        }
        summary.update(
            name_box=self.enc(s["customer_name"]) if s.get("customer_name") else None,
            first_reply=next((x["at"] for x in m if x["role"] == "customer"), None),
            escalated=s.get("escalated", False)
            or s["status"] == "human"
            or any(
                t["action"] in ("Operator takeover", "human", "No reply · human queue")
                for t in s["timeline"]
            ),
            idle_at=s.get("last_customer", 0),
            reminded=bool(s.get("reminded")),
            outbound=sum(x["role"] != "customer" for x in m),
            replied=any(x["role"] == "customer" for x in m),
        )
        touched = max(
            s.get("created", 0),
            m[-1]["at"] if m else 0,
            s["timeline"][-1]["at"] if s["timeline"] else 0,
        )
        c.execute(
            """INSERT INTO cases VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
          state=excluded.state,messages=excluded.messages,status=excluded.status,
          touched=excluded.touched,summary=excluded.summary,customer=excluded.customer""",
            (
                s["id"],
                s["tenant"],
                s["awb"],
                self.enc(s),
                self.enc(m),
                s["ndr"],
                s["customer"],
                s["status"],
                touched,
                json.dumps(summary),
            ),
        )

    def load(self, i):
        with self.db() as c:
            r = c.execute(
                "SELECT state,messages FROM cases WHERE id=?", (i,)
            ).fetchone()
        if r:
            return self.dec(r[0]), self.dec(r[1])
        return None

    def reserve(self, tenant):
        now = time.time()
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "DELETE FROM limits WHERE tenant=? AND at<=?", (tenant, now - 60.1)
            )
            n, oldest = c.execute(
                "SELECT count(*),min(at) FROM limits WHERE tenant=?", (tenant,)
            ).fetchone()
            if n >= 30:
                return max(0.05, oldest + 60.1 - now)
            c.execute("INSERT INTO limits VALUES(?,?)", (tenant, now))
        return 0


def database(path):
    with _lock:
        if path not in _stores or not Path(path).exists():
            _stores[path] = Store(path)
        return _stores[path]
