"""In-place upgrade. No app, volume, tenant, secret or demo creation on Fly."""

import argparse, getpass, json, os, re, secrets, shutil, subprocess, sys, tempfile, time, venv, zipfile
from pathlib import Path

APP = "ndr-rescue-cc19017d2810"
URL = "https://" + APP + ".fly.dev"
REGION = "sin"
RELEASE = "inbox-v2.1"
ROOT = Path(__file__).resolve().parent
HOME = Path.home() / ".ndr-rescue"
ZIP = "Dellivery_NDR_Rescue_Complete_Upgrade.zip"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def execute(args, capture=False, cwd=None):
    return subprocess.run(
        [str(x) for x in args],
        check=True,
        cwd=cwd,
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout


def project():
    for path in (ROOT, ROOT / "NDR-Rescue"):
        if (
            (path / "migrations/002.sql").is_file()
            and (path / "run_tests.py").is_file()
            and (path / "upgrade_ndr_rescue.py").is_file()
        ):
            return path
    require(
        (ROOT / ZIP).is_file(),
        "Keep the matching upgrade ZIP beside this script, or run its extracted copy.",
    )
    # Never overlay the old download or its virtual environment.
    with zipfile.ZipFile(ROOT / ZIP) as z:
        require(
            sum(f.file_size for f in z.infolist()) < 50_000_000, "Unexpected ZIP size"
        )
        for f in z.infolist():
            require(
                f.filename.startswith("NDR-Rescue/")
                and not any(c in f.filename for c in ["..", ":", "\\"]),
                "Unsafe ZIP path",
            )
        require(
            z.read("NDR-Rescue/upgrade_ndr_rescue.py").replace(b"\r\n", b"\n")
            == Path(__file__).read_bytes().replace(b"\r\n", b"\n"),
            "Use the matching ZIP and script",
        )
        work = Path(tempfile.mkdtemp(prefix="ndr-upgrade-"))
        z.extractall(work)
    return work / "NDR-Rescue"


def bootstrap(root):
    # Windows cannot overwrite a running interpreter or .venv under protected folders.
    # Use a separate versioned per-user environment and invoke pip as a module.
    base = Path(os.environ.get("LOCALAPPDATA") or HOME) / "NDRRescue"
    target = base / ("qa-" + RELEASE + "-" + sys.implementation.cache_tag)
    if Path(sys.prefix).resolve() == target.resolve():
        return
    if os.getenv("NDR_QA_REEXEC") == "1":
        return
    for directory in [
        target,
        Path(tempfile.gettempdir()) / ("ndr-" + secrets.token_hex(8)),
    ]:
        try:
            python = directory / (
                "Scripts/python.exe" if os.name == "nt" else "bin/python"
            )
            if not python.is_file():
                venv.EnvBuilder(with_pip=True).create(directory)
            execute(
                [
                    python,
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--no-input",
                    "-q",
                    "-r",
                    root / "requirements-dev.txt",
                ]
            )
            execute([python, "-m", "pip", "check"])
        except (PermissionError, subprocess.CalledProcessError) as e:
            if directory != target:
                raise
            if isinstance(e, subprocess.CalledProcessError) and e.returncode not in (
                1,
                5,
            ):
                raise
            print(
                "Cannot prepare the cached environment. Trying an isolated temporary environment."
            )
            continue
        env = dict(
            os.environ, NDR_QA_REEXEC="1", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"
        )
        raise SystemExit(
            subprocess.call(
                [str(python), str(root / "upgrade_ndr_rescue.py"), *sys.argv[1:]],
                env=env,
                cwd=root,
            )
        )


def ensure_browser():
    if os.getenv("BROWSER_PATH") and Path(os.environ["BROWSER_PATH"]).is_file():
        return
    if os.name == "nt":
        for key in ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"]:
            for name in [
                "Google/Chrome/Application/chrome.exe",
                "Microsoft/Edge/Application/msedge.exe",
            ]:
                if os.getenv(key) and (Path(os.environ[key]) / name).is_file():
                    os.environ["BROWSER_PATH"] = str(Path(os.environ[key]) / name)
                    return
    execute([sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"])


def cli():
    fly = shutil.which("flyctl") or shutil.which("fly")
    if not fly:
        for filename in ("flyctl.exe", "fly.exe", "flyctl", "fly"):
            file = Path.home() / ".fly" / "bin" / filename
            if file.is_file():
                fly = str(file)
                break
    require(
        fly,
        "Install the official Fly CLI at https://fly.io/docs/flyctl/install/ and rerun this script.",
    )
    if subprocess.run(
        [fly, "auth", "whoami"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode:
        execute([fly, "auth", "login"])
    return fly


def operator():
    if os.environ.get("NDR_OPERATOR_TOKEN"):
        return os.environ["NDR_OPERATOR_TOKEN"].strip()
    config = HOME / "deployment.json"
    if config.exists():
        values = json.loads(config.read_text(encoding="utf-8-sig"))
        if values.get("app") == APP and values.get("ADMIN_TOKEN"):
            return values["ADMIN_TOKEN"]
    token = HOME / "operator-token.txt"
    if token.exists():
        return token.read_text(encoding="utf-8-sig").strip()
    return getpass.getpass("Existing operator token (hidden, not saved): ").strip()


def smoke(url, token, upgraded=True, baseline=None, *, public_eval=False):
    require(url == URL, "Refusing a different host")
    import requests

    def get(path, private=False):
        return requests.get(
            URL + path,
            headers={"Authorization": "Bearer " + token} if private else {},
            allow_redirects=False,
            timeout=35,
        )

    health = get("/health")
    require(
        health.status_code == 200 and health.json().get("ok"), "Health check failed"
    )
    require(
        health.json().get("public_eval") is public_eval,
        "Evaluator access differs from the expected mode. No visibility changes allowed.",
    )
    require(get("/api/overview").status_code == 401, "Operator protection failed")
    require(
        requests.post(
            URL + "/api/eval/conversations", json={}, allow_redirects=False, timeout=30
        ).status_code
        in ((422,) if public_eval else (401, 404)),
        "Unexpected evaluator access or validation response",
    )
    overview = get("/api/overview?workspace=sandbox", True)
    require(
        overview.status_code == 200,
        "Use the existing operator token. Set NDR_OPERATOR_TOKEN locally if needed.",
    )
    data = overview.json()
    require(data.get("polling") is True, "Could not verify existing TMS configuration")
    if upgraded:
        require(
            health.json().get("release") == RELEASE
            and "Recovery Inbox" in get("/").text
            and get("/static/desk.js").ok,
            "New release not visible",
        )
        require("breakdown" in data["metrics"], "Analytics upgrade missing")
        if baseline:
            for i in baseline["ids"]:
                require(
                    get("/api/cases/" + i, True).status_code == 200,
                    "Existing case could not be read after update",
                )
            require(
                data["total"] >= baseline["total"],
                "Fewer local shipment records after update. Check the volume.",
            )
        checked = requests.post(
            URL + "/api/inbox",
            headers={"Authorization": "Bearer " + token},
            json={"workspace": "demo"},
            timeout=35,
            allow_redirects=False,
        )
        require(
            checked.status_code == 200 and checked.json()["metrics"]["imported"] == 0,
            "Workspace isolation failed",
        )
    return dict(total=data["total"], ids=[x["id"] for x in data["items"][:2]])


def prop(obj, name):
    return next(
        (
            v
            for k, v in obj.items()
            if k.replace("_", "").lower() == name.replace("_", "").lower()
        ),
        None,
    )


def volume(fly):
    rows = json.loads(execute([fly, "volumes", "list", "-a", APP, "--json"], True))
    require(
        isinstance(rows, list) and len(rows) == 1,
        "Expected exactly one existing Fly volume",
    )
    v = rows[0]
    require(
        prop(v, "region") == REGION
        and prop(v, "name") == "ndr_data"
        and prop(v, "attached_machine_id"),
        "Expected the attached ndr_data volume in Singapore",
    )
    vid = prop(v, "id")
    require(
        isinstance(vid, str) and re.fullmatch("vol_[a-zA-Z0-9]+", vid),
        "Invalid volume identifier",
    )
    return vid


def snapshot(fly, vid):
    def snapshots():
        rows = (
            json.loads(
                execute(
                    [fly, "volumes", "snapshots", "list", vid, "-a", APP, "--json"],
                    True,
                )
            )
            or []
        )
        return {prop(s, "id"): prop(s, "status") or prop(s, "state") for s in rows}

    seen = set(snapshots())
    execute([fly, "volumes", "snapshots", "create", vid, "-a", APP])
    for attempt in range(60):
        current = snapshots()
        for key, status in current.items():
            if key and key not in seen and status == "created":
                print("Verified backup", key)
                return key
        time.sleep(5)
    raise RuntimeError("No completed new snapshot. Deployment was not started.")


def remote_config(fly, *, public_eval=False):
    import tomllib

    raw = execute([fly, "config", "show", "--toml", "-a", APP], True)
    cfg = tomllib.loads(raw)
    require(
        cfg.get("app") == APP and cfg.get("primary_region") == REGION,
        "Unexpected app or region",
    )
    mounts = cfg.get("mounts", [])
    if isinstance(mounts, dict):
        mounts = [mounts]
    require(
        len(mounts) == 1
        and mounts[0].get("source") == "ndr_data"
        and mounts[0].get("destination") == "/data",
        "Expected /data mount missing",
    )
    env = cfg.get("env", {})
    require(
        env.get("DB_PATH", "/data/rescue.db") == "/data/rescue.db"
        and str(env.get("PUBLIC_MODE", "false")).lower() in ("true", "false"),
        "Unsafe deployment configuration",
    )
    require(
        not any(
            x in env
            for x in ("APP_SECRET", "TMS_API_KEY", "ADMIN_TOKEN", "TWILIO_AUTH_TOKEN")
        ),
        "Move credentials to Fly secrets before deployment",
    )
    require(
        not cfg.get("build", {}).get("image"),
        "Expected a Dockerfile build, not a fixed image",
    )
    # Fly secrets may supply visibility flags absent from TOML.
    # smoke() independently verifies the running service before snapshotting.
    if "PUBLIC_MODE" in env:
        require(
            (str(env["PUBLIC_MODE"]).lower() == "true") == public_eval,
            "Configured evaluator visibility differs from the expected mode",
        )
    if public_eval and "ENABLE_EVAL" in env:
        require(str(env["ENABLE_EVAL"]).lower() == "true", "Evaluator is disabled")
    return raw


def deploy(root, token, *, public_eval=False):
    fly = cli()
    vid = volume(fly)
    config = remote_config(fly, public_eval=public_eval)
    before = smoke(URL, token, False, public_eval=public_eval)
    print(
        "Validated existing Singapore app and",
        before["total"],
        "sandbox cases.",
    )
    with tempfile.TemporaryDirectory(prefix="ndr-fly-") as td:
        stage = Path(td)
        for pattern in (
            "Dockerfile",
            ".dockerignore",
            "requirements.txt",
            "server.py",
            "agent.py",
            "engine.py",
            "policy.py",
            "pilot_pins.py",
            "storage.py",
            "tms.py",
            "voice.py",
            "container_start.py",
        ):
            shutil.copyfile(root / pattern, stage / pattern)
        for folder in ("migrations", "static"):
            shutil.copytree(root / folder, stage / folder)
        (stage / "fly.toml").write_text(config, encoding="utf-8")
        snapshot(fly, vid)
        require(volume(fly) == vid, "Attachment changed after backup")
        execute(
            [
                fly,
                "deploy",
                "--config",
                "fly.toml",
                "-a",
                APP,
                "--remote-only",
                "--ha=false",
                "--update-only",
                "--strategy",
                "immediate",
                "--yes",
            ],
            cwd=stage,
        )
    require(volume(fly) == vid, "Verify the original volume before proceeding")
    after = smoke(URL, token, True, before, public_eval=public_eval)
    print("Verified", after["total"], "sandbox records and the private workspace.")
    print("Verified URL", URL)


def main():
    require((3, 11) <= sys.version_info[:2] < (3, 15), "Use Python 3.12 x64.")
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Local tests only")
    group.add_argument(
        "--verify", action="store_true", help="Read-only checks of the upgraded site"
    )
    group.add_argument("--local", action="store_true", help="Run a private local demo")
    parser.add_argument(
        "--expect-public-eval", action="store_true",
        help="Require already-public evaluator routes. Never change visibility.",
    )
    opts = parser.parse_args()
    root = project()
    os.chdir(root)
    os.umask(0o077)
    bootstrap(root)
    if opts.verify:
        smoke(URL, operator(), public_eval=opts.expect_public_eval)
        print("Verified URL", URL)
        return
    ensure_browser()
    execute([sys.executable, "run_tests.py"])
    if opts.check:
        print("Checks passed. No deployment requested.")
        return
    if opts.local:
        folder = HOME / "inbox-local"
        folder.mkdir(parents=True, exist_ok=True)
        token = folder / "operator-token.txt"
        if not token.exists():
            token.write_text(secrets.token_urlsafe(36), encoding="ascii")
        os.environ.update(
            ADMIN_TOKEN=token.read_text().strip(),
            DB_PATH=str(folder / "desk.db"),
            APP_SECRET="",
            BIND="127.0.0.1",
            PORT="8000",
            TMS_API_KEY="",
            VOICE_ENABLED="false",
            PUBLIC_MODE="false",
            ENABLE_EVAL="true",
            SECURE_COOKIES="false",
        )
        print("Local demo http://127.0.0.1:8000 · Token file", token, flush=True)
        execute([sys.executable, "server.py"])
        return
    deploy(root, operator(), public_eval=opts.expect_public_eval)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit(
            "Command failed. Check the CLI output and account access. No credentials have been printed."
        )
    except PermissionError:
        sys.exit(
            "Windows denied file access. Extract to a new writable folder in Downloads and run this copy with Python 3.12. No need to delete your earlier files."
        )
    except (RuntimeError, FileNotFoundError) as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit("Cancelled.")
    except Exception as exc:
        sys.exit(
            "Verification stopped ("
            + type(exc).__name__
            + "). Check Fly status, HTTPS and the saved configuration before retrying."
        )
