# Runtime and data flow

```mermaid
flowchart TD
  A["TMS feed"] --> B["Poller"]
  B --> C["Cases and conversation history"]
  C --> D["Customer chat or eval hook"]
  D --> E["Local delivery policy"]
  E --> F{"Confirmed and valid?"}
  F -->|Clarify| D
  F -->|Yes| G["Durable action queue"]
  G --> H["Rate-limited TMS client"]
  H -->|Acknowledged| C
  H -->|Transient failure| G
  C --> I["Ops desk"]
  I -->|Take over| C
  C --> J["Silence timer"]
  J -->|Once| D
  J -->|Still silent| I
```

One FastAPI process hosts the UI and synchronous API. Its lifespan starts independent polling, reminder and write recovery threads. SQLite WAL runs on one persistent volume. Customer locks serialize conflicting turns without holding a database transaction over the network. All processes must use one worker per deployment. A shared queue and distributed locks would be needed to scale replicas.

## Data model

| Table | Key and purpose |
|---|---|
| cases | Random ID, unique tenant + NDR ID. AWB, customer HMAC, status, indexed activity and limited summary support the queue. Encrypted state includes timeline, language, drafts and confirmation. Encrypted messages include role, text and time. |
| optouts | Tenant and customer fingerprint suppress existing and later chats, independent of the AWB. Without a phone, only that AWB can be matched. |
| jobs | Case and action identify encrypted payload and reply, stable token, attempts and next due time. |
| credentials | Tenant digest maps to encrypted sandbox key for restart recovery. |
| limits | Recent dispatch timestamps per key include retries and polls. |
| brands | Brand name maps to tone, language list and enabled actions. |
| sessions | Hash of random operator session and expiry, with revocation on logout. Existing signed sessions are honored until expiry or logout. |
| requests | Unique case and scoped request key, body MAC and encrypted response. Replay an identical request or return 409 for conflicting reuse. |
| attempts | Composite tenant, AWB and attempt number preserve distinct later attempts while suppressing duplicate event IDs for the same attempt. |
| metadata | Key check and last completed poll statistics. |

storage.py applies migrations/001.sql and 002.sql and imports the older plaintext five-column case table in a transaction. Back up the original database first. Preserve APP_SECRET. Without that variable a local sidecar key is generated. Keep it with a protected backup. Summary fields including AWB, brand and timing are visible in the database. Restrict volume and backup access.

## Decision and consistency

The deterministic agent uses language cues, intent patterns, structured drafts and a small similarity matcher for clarifications. No customer text goes to a model service. STOP has priority even in takeover. A payment link is requested by switching mode. Only TMS can send the link. A slot is checked against the current IST date at proposal, confirmation and dispatch. Serviceability is checked before address submission. Each proposal needs a separate positive turn.

engine.process records the customer turn and pending job atomically. dispatch sends the exact payload and stable idempotency header. Success commits the acknowledgment and deletes the job together. A crash before commit can repeat that HTTP call. The TMS de-duplicates the key. Transient failures return 503 with no false success, then the worker retries. A definitive rejection goes to operator review. STOP suppresses contact locally first. The final acknowledgment is the last agent message. Consent-gated voice is attempted at most once during escalation. An uncertain call is left for review.

## Trade-offs

Polling can lag and a moving paginated feed can shift between pages. A new scan and event identity close gaps. The web chat requires a customer to open a scoped link. The system does not deliver SMS. SQLite keeps deployment simple but has a single point of failure. Rule-based extraction is explainable and economical but cannot understand arbitrary slang. Customer links are bearer capabilities, so protect them and rotate credentials on exposure. Future production work includes per-operator roles, session revocation, retention policies, confirmed delivery reconciliation and tested backups.


## Upgrade details

Version 2 takes a consistent SQLite backup before migrating. It updates summaries without replaying messages. Customer names and receipt payloads are encrypted. An operator query resolves names only when needed. Browser search uses POST to keep names out of URL histories. Inbound receipt identity is independent of text, so identical messages with fresh IDs remain distinct. Each confirmed job stores the original stable carrier token. Operator resume retains collected fields and clears stale approval. The browser displays a checkmark for a saved chat message only.

Dashboard calculations use distinct case records and stored message events. Imported is the number of non-demo cases. Contacted is a case with at least one outgoing web-chat post. Responded requires a customer turn. Resolved includes confirmed RTO. Rescued excludes RTO and counts confirmed recovery requests. The denominator is contacted chats, a stated pilot definition. Times are measured from case creation or first contact. Missing times are unknown. Zero rescues make the unit cost undefined. Estimated costs exclude labor, hosting and other fees.
