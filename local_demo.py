"""Disposable loopback demo for a fresh clone. No carrier credentials required."""

import os
import secrets
import tempfile
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as folder:
        token = secrets.token_urlsafe(36)
        os.environ.update(
            ADMIN_TOKEN=token,
            APP_SECRET=secrets.token_urlsafe(48),
            DB_PATH=str(Path(folder) / "demo.db"),
            BIND="127.0.0.1",
            PORT="8000",
            TMS_API_KEY="",
            ENABLE_EVAL="false",
            PUBLIC_MODE="false",
            VOICE_ENABLED="false",
            SECURE_COOKIES="false",
        )
        import server

        print("Local demo http://127.0.0.1:8000", flush=True)
        print("Local operator token", token, flush=True)
        server.run()


if __name__ == "__main__":
    main()
