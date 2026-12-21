# Dellivery NDR Rescue

A FastAPI service that helps the delivery desk contact customers after a failed delivery. A local multilingual agent collects corrections, asks for confirmation and writes through to the competition TMS. The same application serves the customer chat and authenticated operator desk.

## Start on Windows

1. Extract this ZIP. Use Python 3.12 x64 with the Python launcher. Run `setup.cmd` for local testing or `py -3.12 deploy_ndr_rescue.py` for a private Fly deployment. Python 3.11–3.14 is accepted. This release was tested on 3.12.
2. Setup prepares a virtual environment, installs pinned packages, finds Chrome or Edge or installs Playwright Chromium, initializes SQLite and runs `run_tests.py`. Use `--check` for setup and local tests only.
3. Open the printed URL. Copy the content of `%USERPROFILE%\.ndr-rescue\operator-token.txt` into **Operator token**. There is no shared password. Private customer links work as bearer credentials. Share them only with the intended customer.
4. Select **New demo shipment**, send “tomorrow afternoon” on a day when tomorrow is allowed, then “yes”. Inspect the timeline, refresh, and try takeover or STOP on another case. **TMS sandbox** shows the configured tenant. Its confirmed actions change sandbox data.

Local mode uses a fresh demo workspace unless a sandbox key exists. To start polling immediately, set TMS_API_KEY before the first setup. The cloud wizard creates a tenant if missing. For repeat installs, the saved state takes precedence. The data directory belongs to the user, outside Git.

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

- `python run_tests.py` runs offline suites including an actual local Chromium session. BROWSER_PATH can point to an existing browser executable. `--pilot PATH` compares the local redaction to the extracted original. `--live` creates a disposable sandbox tenant and performs real writes. `--url HTTPS_URL` also checks a previously deployed installation from this computer.
- Pilot JSONL files are included only in the private ZIP. For a Git clone, run `python import_pilot.py PATH_TO_ORIGINAL_PILOT.zip` with an authorized copy first. The server itself needs neither dataset. No customer names, phone fields or original street lines are kept in the events fixture. The contest conversations include simulated address examples.
- The competition page names d2fx6o52qv8n2b.cloudfront.net. The older pilot README points to a different hostname. The application uses the competition endpoint verified during testing.

## Feature status and AI usage

Polling, durable write-back, serviceability, multilingual confirmation, reminders, takeover, scoped chat, brand controls and estimated costs are implemented. Live carrier tests use the sandbox. The phone adapter is consent-gated and tested with a substitute provider. No hosted URL has been verified. See REQUIREMENTS_MATRIX.md, PROJECT_STATUS.md and TEST_REPORT.md. AI assisted with coding, tests, debugging and documentation. AI_USAGE_LOG.md describes the division of work. Review and understand every file before attesting to authorship.

