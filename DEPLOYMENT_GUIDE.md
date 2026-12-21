# Deployment and maintenance

## Private Fly.io deployment from Windows

No cloud account is bundled. Use an account you control with permission to create a Machine and a volume. Check Fly.io pricing before accepting charges. This setup uses one always-on shared CPU Machine, 512 MB memory and one 1 GB volume. Billing can continue while resources exist. The project has no mandatory AI subscription.

1. Install Python 3.12 x64 with the launcher and extract the ZIP. Open PowerShell in the NDR-Rescue directory.
2. Run `py -3.12 deploy_ndr_rescue.py`. Alternatively place the matching ZIP and script in an empty directory and run the script. It safely extracts its own release if the project folder is absent.
3. The wizard creates .venv, installs the lock files, detects Chrome or Edge or installs Chromium, generates separate secrets and initializes a local test DB. All four offline test groups must pass. A private smoke tenant is created during cloud setup if needed. Use `--check` to stop before cloud setup or `--local` to start the local server.
4. Approve installation of Fly's CLI if missing. Complete Fly sign-in in the browser when requested. A Fly personal organization is the default. Use `--org YOUR_ORG` or `--region REGION` on the first run when needed. Mumbai (bom) is the configured default. If Fly requires a payment method or organization verification, finish that in your own account. Type DEPLOY only if you accept the charges.
5. The wizard creates the app and persistent volume, stages secrets via stdin, deploys from the Dockerfile and checks HTTPS, private access, operations, a Hindi chat, DB readback, real TMS confirmation and polling. It prints a verified URL only after these checks pass. The application initializes the real volume at startup. The local test DB is separate.
6. Open the printed link. Read the operator token from `%USERPROFILE%\.ndr-rescue\operator-token.txt`. Keep `deployment.json` and that token file private. Protect the Windows user account and back up the settings securely. The network can reach the login page. The private desk and evaluation hooks require authorization. A customer link grants access to one conversation.

To rerun checks, pass `--verify https://YOUR-APP.fly.dev` to the same script on the same computer. This creates one local demo in the hosted desk and a separate sandbox tenant for verification. No phone calls are enabled by default. A new run uses the saved app and volume. If the app was created but setup stopped before the state was saved, verify ownership in Fly before correcting any state. Never reinitialize a missing production volume. Review Fly logs without posting credentials. If account access is unavailable, setup.cmd runs offline on the PC.

## Public testing after the owner approves

Run `py -3.12 deploy_ndr_rescue.py --public-eval`, enter PUBLIC and confirm the deployment. This opens the competition hooks and keeps the operator console authenticated. Run the private command again to disable public hooks. Verify anonymously in a new browser and use a disposable key against both endpoints. Arrange a separate supervised operator demonstration if required. Never post the admin token, TMS key, .env or private chat URLs to a public repository.

## Docker and operations

Copy .env.example to .env and supply independent ADMIN_TOKEN, APP_SECRET and TMS_API_KEY. Generate each local secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Run `docker compose up -d --build`. It binds to loopback. Put it behind HTTPS before remote use and set SECURE_COOKIES=true. Keep one worker. Compose retains the named volume. Never run down with volume removal unless intentionally discarding state.

- The poller continuously walks open pages, then waits POLL_SECONDS. Check the latest poll time and invalid counter. Inspect /health, recent human cases, failed syncs, free disk space, price and availability daily through 31 January 2027. An always-on setting cannot guarantee uptime. Keep billing funded and the sandbox available.
- Take encrypted backups using SQLite's online backup API or stop writes and copy the DB with its WAL. Keep APP_SECRET separately. Test restore into a private environment before replacing a volume. Retain the previous image. Deploy with one Machine and plan short downtime during upgrades.
- Message and call cost defaults are assumptions. Set MESSAGE_INR and CALL_INR to the actual rates. Twilio is optional. Only enable VOICE_ENABLED=true with an authorized account, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM and a comma-separated VOICE_CONSENT_NUMBERS list in E.164 format. Set these as environment variables before deploying. Use only your own verified test recipient with explicit consent on a new polling event. The adapter never calls arbitrary pilot numbers. Disable by explicitly setting VOICE_ENABLED=false on redeploy.
- If a verification fails, inspect `fly status -a YOUR_APP` and `fly logs -a YOUR_APP`. Rerun verification after recovery. A successful build alone is insufficient. The app does not depend on ChatGPT, a foreground browser or the Windows machine once deployed.

