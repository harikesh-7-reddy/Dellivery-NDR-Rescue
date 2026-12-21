# Upgrade test report · 21 December 2026

The release register in TEST_CASES.csv has **84 passed, 0 failed and 5 blocked** entries. The two dataset tests each count as one entry. Rows, turns and nested assertions do not add to the register count. Evidence is in docs/test-evidence.txt and the referenced test functions. Historical deployment and prior carrier checks are excluded from these counts.

| Scope | Result on this upgrade |
|---|---|
| Automated Python tests | 72 passed, comprising 41 retained or adapted checks and 31 new cases. Includes endpoint contracts, concurrent actions, migrations, brand rules, consent, invalid input, injection, retry and session handling. |
| Pilot | All 300 offline gold conversations passed. Original samples matched the supplied copy. All 2,000 NDRs matched after redaction and were imported through a substituted feed. Four duplicates and two invalid records were ignored. |
| Browser | Five groups passed in real headless Chromium against temporary local uvicorn processes. Desktop, mobile guest, mobile desk, tablet and restart. Included invalid login, profile sign-out, chat rendering, filters, analytics separation, policy changes, takeover and STOP. |
| Carrier | Three live checks passed on a fresh disposable sandbox tenant. Read 51 distinct records across pages, verified a serviceable pincode and checked a confirmed reattempt against its shipment timeline after repeated confirmation. Only one live shipment was changed. Other writes, injected failures and provider calls were verified locally using substitutes in this release. |
| Existing deployment | Two baseline checks passed. The root and health endpoint returned 200. The operator overview and empty evaluator-start request returned 401 anonymously. These checks concern the previous release. No new hosted demo, messages or customer records were created. |
| Blocked | The new Fly release and authenticated cloud readback require the owner's CLI and operator authorization. Anonymous evaluator verification remains disabled pending approval. A real call needs provider credentials and a consented destination. Native Windows execution and production Docker build were unavailable in this Linux environment. |

## Execution and fixes

Ran `python upgrade_ndr_rescue.py --check` on Linux with Python 3.12.16, installed locked dependencies, pip check and Chromium 158 using BROWSER_PATH. The launcher completed the local test path. The deployment branch was exercised with substitute CLI responses only. A controlled PermissionError forced the alternate environment path. The original Windows failure was not reproduced on a Windows machine.

Initial focused checks exposed a Tamil online-payment inflection, a house number being reused as a landmark, a popup readiness race and an invalid TOML test fixture. Corrections were verified before the full green run. No screenshot accompanied the upgrade instructions. The implementation follows the described layout and was visually reviewed at desktop size. Pixel matching is unverified.

Run `python run_tests.py --pilot PATH_TO_EXTRACTED_PILOT` for source comparison. The optional `--live` suite performs more live actions on a disposable tenant, including intentional loss of a response. It is separate from everyday offline QA. For a deployed update use `python upgrade_ndr_rescue.py --verify`. Do not infer production delivery outcomes or complete security coverage from these checks.

