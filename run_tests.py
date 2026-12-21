"""One private regression command. Network writes require explicit --live or --url."""

import os, sys, argparse, subprocess
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use a fresh carrier QA tenant and inject a lost response",
    )
    parser.add_argument(
        "--pilot", help="Compare redacted rows to the original extracted pilot folder"
    )
    parser.add_argument("--url", help="Additionally smoke-test your HTTPS deployment")
    opt = parser.parse_args()
    env = dict(
        os.environ,
        ENABLE_EVAL="false",
        PUBLIC_MODE="false",
        TMS_API_KEY="",
        ADMIN_TOKEN="",
        APP_SECRET="",
        PYTHONUTF8="1",
        SECURE_COOKIES="false",
        VOICE_ENABLED="false",
        DB_PATH=":memory:",
        REMINDER_SECONDS="1800",
        HANDOFF_SECONDS="3600",
    )
    groups = [
        ("Unit/API", ["-m", "unittest", "discover", "-v"]),
        ("Conversations", ["evaluate.py"]),
        (
            "NDR",
            [
                "-c",
                "import evaluate,sys;evaluate.events(sys.argv[1] or None)",
                opt.pilot or "",
            ],
        ),
        ("Browser", ["browser_tests.py"]),
    ]
    if opt.live:
        groups.append(("Carrier", ["live_tests.py", "--replay"]))
    if opt.url:
        from upgrade_ndr_rescue import URL

        if opt.url.rstrip("/") != URL:
            parser.error("Use the configured private app")
        groups.append(("Deployment", ["upgrade_ndr_rescue.py", "--verify"]))
    failed = []
    for title, params in groups:
        print("\n==", title, "==", flush=True)
        result = subprocess.run(
            [sys.executable, *params], env=os.environ if title == "Deployment" else env
        )
        if result.returncode:
            failed.append(title)
    print(len(groups) - len(failed), "groups passed.", len(failed), "failed.", *failed)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
