-- Additive upgrade. Existing case state and credentials stay encrypted.
CREATE TABLE IF NOT EXISTS sessions(
    token_hash TEXT PRIMARY KEY,
    expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires);
CREATE TABLE IF NOT EXISTS requests(
    case_id TEXT NOT NULL REFERENCES cases(id),
    request_id TEXT NOT NULL,
    body_mac TEXT NOT NULL,
    response TEXT,
    PRIMARY KEY(case_id,request_id)
);
CREATE TABLE IF NOT EXISTS attempts(
    tenant TEXT NOT NULL,
    awb TEXT NOT NULL,
    attempt_no INTEGER NOT NULL,
    case_id TEXT NOT NULL REFERENCES cases(id),
    PRIMARY KEY(tenant,awb,attempt_no)
);

