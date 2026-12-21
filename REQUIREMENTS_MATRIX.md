# Requirement map

Sources are the Round 2 statement, client brief, kick-off transcript, 2,000 event rows and 300 sample conversations. Tests below refer to TEST_CASES.csv. Documentation was reviewed separately. Scores are the official group allocations. The rubric supplies a pooled bonus and no per-item split. Functional evidence is local unless explicitly marked live. Hosted acceptance of this upgrade remains pending.

| Official group | Points | Implementation | Verification |
|---|---:|---|---|
| M1 Discovery | 10 | docs/discovery.md covers operations, pilot scope, baseline, targets, risk and measurement | Reviewed against both client documents. No measured RTO improvement claimed. |
| M2 Carrier integration | 15 | tms.py, storage.py and engine.py poll pages, persist the quota, retry with backoff and protect writes | TMS-1 live. DATA-2, QA-035 and QA-063–067 include substituted failure and polling scenarios. |
| M3 Conversation | 20 | agent.py, policy.py, engine.py and static/ serve WhatsApp-style chat, collect and confirm actions, remind once and escalate | DATA-1 passed 300/300. QA-001–023, QA-025 and WEB-2. Includes denial, refusal, abuse, corrections and negative confirmations. |
| M4 Write-back | 15 | Durable encrypted jobs, carrier idempotency keys, scoped message receipts and per-case activity | TMS-3 live reschedule. QA-024, 029, 034, 053–054 and 069 cover races, failed writes and restart recovery. |
| M5 Ops | 15 | Recovery Inbox, case search, filters, links, takeover, resume and analytics | WEB-1–5 and QA-030–032. Separate sandbox and demo dashboards. |
| M6 Safety | 10 | No third-party model prompts. Sensitive chat data encrypted. STOP suppression, limited authority, passwordless operator token, rate limits and scope checks | QA-027–029, QA-051, QA-056–059, QA-070 and HOST-2. No external penetration audit. |
| G1 Outcomes and cost | Unallocated | evaluate.py, engine.metrics and Analytics | DATA-1 and QA-030, QA-055. Configurable estimated cost per action-based rescue. |
| G2 Brand policy | Unallocated | Operator brand settings persist tone, allowed actions and languages | QA-052 and WEB-3. Checked on approval as well as opening. |
| B1 Voice | Pooled +30 | voice.py and engine.tick use opt-in contacts and a single attempt | QA-072 substituted provider passed. OPEN-3 live call blocked. |
| B2 Serviceability | Pooled +30 | TMS.check before address write and local demonstration pins | TMS-2 live. QA-065 and QA-066 for rejected and corrected pins. |
| B3 Native Hindi or Tamil | Pooled +30 | Native templates and multilingual understanding | DATA-1, QA-010, QA-013 and WEB-2. Telugu is an owner-requested extension. |
| Engineering | 15 | Deployment guard, Docker, tests, source, migrations, documentation and two Git bundles | QA-033, QA-036–041, WEB-5, HOST-1–2. OPEN-1, 2, 4 and 5 remain unverified. Public repo requires owner action. |

## What the statement actually requires

- No registration, separate operator/customer/evaluator accounts, passwords or role hierarchy were specified. Operators use a private token and eight-hour session. A customer opens a scoped link without creating an account.
- The evaluator must be able to call the two exact API hooks with the documented payloads and without an operator session during judging. The original brief does not require anonymous access to protected operations data. Public evaluation is currently disabled. Approval and testing in a clean browser remain necessary. See API_DOCUMENTATION.md and QA-068.
- The supplied contracts name no additional model tools. The implementation maps actions to the sandbox routes. Polling is an accepted alternative to webhooks. No mandatory paid AI model is specified.
- The original four conversation styles are English, Hinglish, Hindi and Tamil. The extra Telugu path, richer analytics, retry receipts and operator account menu are enhancements. The materials do not supply an exact rescue-rate denominator. The app states its operational definition.
- Only features working at the submitted URL earn live credit. The repository must be public after unlock, reflect genuine work, omit secrets and restricted data, and include deployment notes, architecture and AI usage. The owner must understand the code, complete the walkthrough and submit personally.

