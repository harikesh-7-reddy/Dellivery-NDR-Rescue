# HTTP contract

Send JSON with Content-Type application/json. Only /health, assets and the login screen are open by default. Operator calls require an eight-hour HttpOnly SameSite session or Authorization header with Bearer and the generated operator token. Never put keys in URLs.

## Competition hooks

ENABLE_EVAL=false returns 404. ENABLE_EVAL=true and PUBLIC_MODE=false require operator authentication. After explicit approval PUBLIC_MODE=true opens just the two competition hooks. The TMS key and opaque ID are scoped credentials. Do not expose your polling key.

| Method and path | Request | Success |
|---|---|---|
| POST /api/eval/conversations | `{"awb":"AWB_FROM_SANDBOX","tms_api_key":"YOUR_TEST_KEY"}` | `{"conversation_id":"opaque","messages":[{"text":"opening"}]}` |
| POST /api/eval/conversations/{id}/messages | `{"text":"tomorrow evening"}` | `{"messages":[{"text":"confirmation prompt"}]}` |

Send the returned ID unchanged. A separate positive message triggers the carrier call before success. A closed chat or human takeover may produce an empty array. STOP calls the carrier and suppresses the customer. Unknown AWB returns 404. Bad JSON or invalid data returns 422. Authentication and scope failures return 401 or 403. Pending conflicting messages return 409. Body and media restrictions return 413 or 415. Throttling returns 429. An unavailable carrier returns 503. A queued write retains its original key.

## Operator and customer routes

| Route | Use |
|---|---|
| GET /health | Database readiness and evaluation visibility |
| POST /api/login and /api/logout | Send {"token":"your generated token"} or {} respectively |
| POST /api/inbox | Operator JSON body with workspace demo or sandbox, status, search and page. Search also checks encrypted customer names. Prefer this route for names. |
| GET /api/overview | workspace all, demo or sandbox. Optional status, search and page. 40 summaries per page. Metrics cover the workspace. |
| GET /api/list and /api/cases/{i} | Paged legacy detail list of 50 or one owned conversation |
| POST /api/demo | Optional reason, language, customer_name and brand. No TMS mutation. |
| POST /api/chat/{i} | Operator tests a customer turn with text. Sandbox writes are real. |
| POST /api/takeover/{i} | {} to take over, {"text":"May I help?"} to reply, {"resume":true} to resume |
| GET /api/brand?name=Demo and POST /api/brand | POST expects name, tone friendly or direct, languages from en, hi, hinglish, ta, te and actions from reattempt, address_update, prepaid, rto |
| POST /api/link/{i} | Returns a fragment for a scoped chat. Never share it publicly. |
| GET and POST /api/customer | Pass the chat capability in X-Chat-Token. POST accepts text. Returns only that chat. |

## Carrier tools

The supplied problem, brief and transcript define two hook paths and TMS contracts. They give no separate named model function schema. The internal actions below map to the verified sandbox. All carrier calls use HTTPS at https://d2fx6o52qv8n2b.cloudfront.net and Bearer authentication. POST writes send Idempotency-Key.

| Code | Method and URL | Parameters |
|---|---|---|
| TMS.events | GET /v1/ndr | status=open, page, per_page=50, optional awb |
| TMS.check | GET /v1/pincodes/{pincode} | Six digits. Require serviceable and a valid response. |
| reattempt | POST /v1/shipments/{awb}/reattempt | date YYYY-MM-DD, slot morning/afternoon/evening, note |
| address_update | POST /v1/shipments/{awb}/address | line1, landmark, city, pincode |
| prepaid | POST /v1/shipments/{awb}/payment-mode | mode prepaid |
| rto | POST /v1/shipments/{awb}/rto | reason |
| opt_out | POST /v1/shipments/{awb}/opt-out | {} |
| Test inspection | GET /v1/shipments/{awb} | Check timeline and updated fields |
| Sandbox provisioning | POST /v1/sandbox/tenants | name |

Polling was selected from the two permitted ingestion options. There is no webhook endpoint.


## Retry identity and visibility

The two evaluator schemas remain unchanged. The desk and customer client also send an optional Idempotency-Key header for mutations. A message_id body field is accepted where the header is absent. Reuse the same ID only when retrying the same intent. The same text with a new ID is a new turn. Without an ID, identical free-text requests cannot be distinguished reliably. Terminal-state and carrier deduplication still protect write-backs. Headers are scoped by case and customer or operator role. A conflicting reuse returns 409. Scoped chat tokens never authorize the operator view.

While a write is queued, repeating its confirmation before the retry time
returns HTTP 503 and leaves the scheduled attempt in place. A different
request ID cannot trigger that job and returns HTTP 409. After success, the
original ID and body replay the stored reply. A rejected ID cannot claim
the result of a later action. Send STOP as a new turn to cancel queued
delivery changes for the same customer and tenant. Local suppression takes
effect even if the carrier is unavailable.

Login uses the existing operator token, returns an HttpOnly cookie with eight-hour expiry and honors server-side logout. A login source is limited to ten attempts per minute within the running process. Public self-registration and separate evaluator identities are outside the supplied brief. The operator workspace requires authentication. When /health reports public_eval=true, evaluators supply their own sandbox key and AWB to start a conversation, then use its opaque ID for messages. Keep keys and chat links private.
