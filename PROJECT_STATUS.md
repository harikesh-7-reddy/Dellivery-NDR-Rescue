# Release candidate inbox-v2.1 · 25 December 2026

The live homepage displayed the operator sign-in form. Its health endpoint
reported inbox-v2 and public evaluation enabled before this update.
The candidate adds a check for that existing access mode without changing it.
The updater verifies that anonymous operator access stays blocked.

| Check | Result for the candidate |
| --- | --- |
| Python unit and API tests | 106 passed, including four new release tests |
| Offline conversations | 300 matched out of 300 |
| NDR replay | 2,000 imported, four duplicates suppressed, two malformed records skipped |
| Browser automation | Pending on Windows. The build environment lacked Chromium and the download was blocked. |
| Deployment and full live sandbox replay | Pending on the authorized machine |

The local release tests exercise private, disabled and public evaluator
routes using FastAPI with temporary SQLite storage. They also check that a
visibility mismatch stops the update before a snapshot. The Fly CLI is
simulated in the deployment test. Live carrier writes were excluded.

See [deployment steps](DEPLOYMENT_GUIDE.md), [recovery tests](docs/qa-2026-12-24.md)
and [final checks](SUBMISSION_CHECKLIST.md). Keep the application accessible
through 31 January 2027.
