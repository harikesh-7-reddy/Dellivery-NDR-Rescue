# Dellivery NDR Rescue

A FastAPI service that helps the delivery desk contact customers after a failed delivery. A local multilingual agent collects corrections, asks for confirmation and writes through to the competition TMS. The same application serves the customer chat and authenticated operator desk.

## Start on Windows

Extract the private ZIP. In its NDR-Rescue folder, run `py -3.12 upgrade_ndr_rescue.py` from the computer authorized for the existing private Fly application. The updater tests the code, validates the Singapore volume, snapshots it and redeploys the same application. It preserves cloud credentials and does not create a new service. See DEPLOYMENT_GUIDE.md before running it. The current production login uses the existing operator token in `%USERPROFILE%\.ndr-rescue\operator-token.txt` or the existing deployment settings. No universal login exists.

For a local test use `setup.cmd`, then enter the local token from `%USERPROFILE%\.ndr-rescue\inbox-local\operator-token.txt`. This local demo is separate from Fly. Run `py -3.12 upgrade_ndr_rescue.py --check` for QA only. Python 3.12 is recommended. Use the first install with network access to obtain dependencies.

In Demo choose the reason and language, optionally set a customer alias and brand in the sliders menu, then choose New demo. Try “I am at work, come tomorrow evening” on a day when tomorrow is allowed. Correct it to “actually morning”, then confirm. Refresh the timeline. Use a new chat for STOP or takeover. Only sandbox confirmations can change external test records. The Analytics page separates workspaces and labels estimated costs.

## Manual setup

Use Python 3.12. These commands are for a POSIX shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install --only-shell chromium
python run_tests.py
export ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(36))')"
export APP_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export ENABLE_EVAL=true PUBLIC_MODE=false
python server.py
```

Save these generated values privately before stopping the process. Changing APP_SECRET prevents database decryption. The manual server reads process variables. Docker Compose loads .env. Use .env.example as a schema only. Production needs requirements.txt, one process, persistent DB_PATH and HTTPS. See DEPLOYMENT_GUIDE.md.

## Tests and data

Run `python -m unittest discover -q` for the offline unit and API suite without
the private pilot. For multilingual examples, test coverage and current limits,
see [December 23 QA](docs/qa-2026-12-23.md). The December 22 tests covered the
earlier deployed version. This change still needs deployment and a live check.

- `python run_tests.py` runs offline suites including an actual local Chromium session. BROWSER_PATH can point to an existing browser executable. `--pilot PATH` compares the local redaction to the extracted original. `--live` creates a disposable sandbox tenant and performs real writes. `--url HTTPS_URL` also checks a previously deployed installation from this computer.
- Pilot JSONL files are included only in the private ZIP. For a Git clone, run `python import_pilot.py PATH_TO_ORIGINAL_PILOT.zip` with an authorized copy first. The server itself needs neither dataset. No customer names, phone fields or original street lines are kept in the events fixture. The contest conversations include simulated address examples.
- The competition page names d2fx6o52qv8n2b.cloudfront.net. The older pilot README points to a different hostname. The application uses the competition endpoint verified during testing.

## Feature status and AI usage

Polling, durable write-back, serviceability, multilingual confirmation, reminders, takeover, scoped chat, brand controls and estimated costs are implemented. Live carrier tests use the sandbox. The phone adapter is consent-gated and tested with a substitute provider. The December 22 operator log reported five successful evaluator checks on the deployed build using disposable sandbox shipments. See REQUIREMENTS_MATRIX.md, PROJECT_STATUS.md and TEST_REPORT.md. AI assisted with coding, tests, debugging and documentation. AI_USAGE_LOG.md describes the division of work. Review and understand every file before attesting to authorship.


## Current release

The upgrade adds Telugu alongside English, Hinglish, Hindi and Tamil. It includes request receipts, session revocation, automatic v1 backups and the three-pane Recovery Inbox. The setup and update scripts preserve separation between the local demo and the existing cloud app. Test logs and open external checks are in TEST_REPORT.md and TEST_CASES.csv. Git clones must use import_pilot.py with the authorized original ZIP before running dataset tests. The public-source bundle excludes client documents and fixtures.
