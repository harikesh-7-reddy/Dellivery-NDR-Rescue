# Dellivery NDR Rescue

A FastAPI service that helps the delivery desk contact customers after a failed delivery. A local multilingual agent collects corrections, asks for confirmation and writes through to the competition TMS. The same application serves the customer chat and authenticated operator desk.

## Start on Windows

For a fresh clone, open Command Prompt in the repository. These commands
use synthetic data and a new temporary database. Python 3.12 is recommended.

~~~bat
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
python -m unittest discover -q
python -m playwright install --only-shell chromium
python browser_tests.py
~~~

**Test login** — There is no shared operator password. For an interactive
demo in the activated environment, run the following in Command Prompt.
Keep the window open. Copy the generated token only into the local sign-in
form at http://127.0.0.1:8000. This demo uses a fresh database on each run.

~~~bat
python local_demo.py
~~~

The [live inbox](https://ndr-rescue-cc19017d2810.fly.dev/) requires operator
authorization. Judges can use the two evaluator routes with their own sandbox
key as described in [API documentation](API_DOCUMENTATION.md). See
[release status](PROJECT_STATUS.md) before deploying from an authorized PC.

In Demo choose the reason and language, optionally set a customer alias and brand in the sliders menu, then choose New demo. Try “I am at work, come tomorrow evening” on a day when tomorrow is allowed. Correct it to “actually morning”, then confirm. Refresh the timeline. Use a new chat for STOP or takeover. Only sandbox confirmations can change external test records. The Analytics page separates workspaces and labels estimated costs.

## Manual setup

Use Python 3.12. These commands are for a POSIX shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install --only-shell chromium
python -m unittest discover -q
python browser_tests.py
python local_demo.py
```

The demo discards its temporary database on exit. For a persistent deployment use server.py and save the generated secrets privately. Changing APP_SECRET prevents database decryption. The manual server reads process variables. Docker Compose loads .env. Use .env.example as a schema only. Production needs requirements.txt, one process, persistent DB_PATH and HTTPS. See DEPLOYMENT_GUIDE.md.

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
