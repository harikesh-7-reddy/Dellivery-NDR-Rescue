# Execution report • 21 December 2026

The release was exercised on Linux, Python 3.12.16 and headless Chromium 158. The pinned requirements installed in an isolated environment. pip check found no broken requirements. The application ran under uvicorn for the browser checks. See docs/test-evidence.txt for the test names and captured output with machine paths removed.

| Check | Passed | Failed | Evidence and boundary |
|---|---:|---:|---|
| Unit, API, integration and release tests | 41 | 0 | Original 14 plus 23 workflow and 4 release checks. Includes authorization, brand rules, session boundaries, PII storage, invalid dates, injections, unsupported pins, concurrent confirmations, timeout replay, opt-outs and cost. CLI planning uses a substitute Fly CLI. |
| Offline outcomes | 300 | 0 | Supplied English, Hinglish, Hindi and Tamil turns. Fixed Monday 21 December 2026, offline tool calls. Checks expected action count, slots, address fields, invalid first pin, payment mode and unanswered handoffs. |
| Pilot ingestion | 2,000 | 0 | Parsed and compared with the original after removing personal fields. Imported via the poller with a substitute feed. Four repeated rows suppressed and two malformed inputs skipped. |
| Browser scenarios | 4 | 0 | Desktop, mobile customer, mobile desk and process restart. Real local HTTP. Isolated temporary database and fresh browser context. |
| Real carrier action scenarios | 5 | 0 | TestClient exercised the eval routes against a disposable live sandbox tenant. Each action produced one matching timeline entry despite a repeated message. |
| Real retry and pagination scenario | 1 | 0 | Read 51 distinct records across pages. Locally discarded a successful carrier reply. Two successful POSTs with one key resulted in one reschedule. |
| Real background feed scan | 1 | 0 | 1,997 open rows on the already exercised sandbox tenant and zero invalid rows. This is separate from the supplied 2,000-row fixture. |
| Unattended timer scenario | 1 | 0 | A local demo on accelerated timers in a separate worker reached human status after an opening and one reminder. No open browser. |

These counts use different units. Do not present them as independent production customers. The first integrated run passed 292 conversations. Eight Hinglish cases described lack of cash and willingness to pay online. Narrower negation handling fixed all eight. The initial browser launcher was unavailable, so the test used a working headless Chromium binary via BROWSER_PATH. The final offline run through `python deploy_ndr_rescue.py --check` passed all four groups. The real carrier checks ran separately. No hidden competition data was used.

## Blocked external checks

Three groups remain unverified. The private cloud deployment and hosted persistence check need the owner's Fly account. Anonymous evaluator access requires owner approval and that deployment. A real phone call needs authorized provider credentials and consent. The voice adapter was tested using a substituted provider response. No telephone calls were made. Windows-native execution and Docker builds were not run in this Linux workspace. No claim of continued uptime, production delivery success, independent penetration testing or a vulnerability-free release is made.

Run `python run_tests.py` locally. Add `--live` to create disposable test shipments and exercise real carrier writes, `--pilot DIRECTORY` to compare source files, or `--url HTTPS_URL` to check an existing deployment with saved settings. Keep real secrets out of logs.

