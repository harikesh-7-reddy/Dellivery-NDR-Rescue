# Private update on the existing Fly app

Target **ndr-rescue-cc19017d2810** in Singapore (sin). The existing site is https://ndr-rescue-cc19017d2810.fly.dev/. The updater only targets that host, one attached ndr_data volume and /data/rescue.db. It cannot create an app or volume, import cloud secrets or toggle public evaluation. No new tenant, hosted demo or carrier activity is required for verification. An in-place deploy may cause a brief interruption.

## Windows

1. Extract Dellivery_NDR_Rescue_Complete_Upgrade.zip into a fresh writable directory. Open PowerShell in NDR-Rescue. Alternatively, place the matching ZIP and standalone update script together in an empty folder.
2. Use the PC that holds the existing Fly login and operator token. With Python 3.12 x64 installed, run the following command.

```powershell
py -3.12 upgrade_ndr_rescue.py
```

If Python is installed without the launcher, use `python upgrade_ndr_rescue.py`. The script locates flyctl on PATH or in the standard .fly directory and starts the official login flow only when required. If the CLI is missing, install it using https://fly.io/docs/flyctl/install/ first. Use the account that owns the deployment. The local operator credential comes from NDR_OPERATOR_TOKEN, the matching deployment.json or %USERPROFILE%\.ndr-rescue\operator-token.txt. Otherwise the script prompts privately. It does not overwrite these files. Never send tokens in chat or push them to GitHub.

3. Environment preparation uses a versioned, writable user folder, separate from the old .venv. A denied environment creation triggers a fresh temporary path. The update does not replace its running interpreter. pip runs as a module. Native Windows and user security policy may still affect permissions. A Python test injects PermissionError and checks the alternative path.
4. The script installs pinned dependencies, detects a local browser or installs Playwright Chromium, tests a temporary database and runs all offline groups. It checks the remote app, volume, login, current records and private flags. It reads the deployed TOML and keeps it for the update. It requests a Fly snapshot, waits for a new snapshot with status created and rechecks volume identity. See https://fly.io/docs/volumes/snapshots/. A snapshot can count toward the account’s storage usage.
5. Only allowlisted application files are staged. Source datasets, test keys and Git history are excluded from the Docker context. The update uses one existing process group and keeps the volume. On startup the SQLite migrator takes an additional verified pre-v2 copy before changing an existing v1 database. Its additive migration retains cases, encrypted credentials, jobs, opt-outs and brand rules.
6. The script verifies release inbox-v2, HTML and assets, private evaluation, API authorization, the demo filter, existing case readback and the original volume ID. It prints the verified URL on success. Sign in as before and select TMS sandbox. Existing names and payment details are enriched when open NDRs are next polled. Missing carrier values stay unavailable.

## Recovery and checks

- `py -3.12 upgrade_ndr_rescue.py --check` runs local QA without Fly access. `--local` starts a separate loopback demo. Its token is under %USERPROFILE%\.ndr-rescue\inbox-local. `--verify` makes read-only checks of the updated Fly site. Run that flag after a slow restart instead of redeploying.
- If the account, target, region, credentials, attachment or snapshot cannot be verified, resolve that failure before continuing. Check `fly status -a ndr-rescue-cc19017d2810` and `fly logs -a ndr-rescue-cc19017d2810` locally. Never paste logs containing credentials.
- If a release is unhealthy, pause writes, retain the encrypted volume, check the deployed image history and restore the last working image with the matching database backup and original APP_SECRET under maintenance. Do not overwrite a live DB or delete the volume. A full Fly snapshot restore may require an additional volume and separate owner approval. The updater never attempts that action.
- Monitor /health, the time of the last successful poll, resolution latency, exceptions and disk usage through 31 January 2027. Review billing and restore drills. One machine does not guarantee continuous availability.

## Evaluation and independent hosting

The owner has not approved public testing. Leave PUBLIC_MODE=false. Only after approval, set PUBLIC_MODE=true with ENABLE_EVAL=true on the existing deployment and retest the two hooks without a cookie in a fresh session. Operator routes remain private. Restore private mode after the permitted testing window. The private updater intentionally refuses a public configuration.

For an isolated Docker host, copy .env.example to .env, set private ADMIN_TOKEN, APP_SECRET and TMS_API_KEY, then run `docker compose up -d --build`. Use a single worker, persistent SQLite volume, HTTPS and SECURE_COOKIES=true for remote access. Preserve the original APP_SECRET if moving data. The production image starts with a volume permission check and drops privileges before serving.

The optional phone adapter requires VOICE_ENABLED=true, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM and a comma-separated VOICE_CONSENT_NUMBERS list of explicit authorized E.164 destinations. No live call was made. The updater never changes these secrets. MESSAGE_INR and CALL_INR are configurable rate assumptions.

