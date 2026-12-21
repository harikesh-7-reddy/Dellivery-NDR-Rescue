"""Run with Python 3.11-3.14. Private by default. No secrets in commands or in Git."""

import argparse, json, os, re, secrets, shutil, subprocess, sys, time, venv, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = "Dellivery_NDR_Rescue_Final_Submission.zip"
HOME = Path.home() / ".ndr-rescue"
STATE = HOME / "deployment.json"


def project():
    for root in (ROOT, ROOT / "NDR-Rescue"):
        if (root / "requirements-dev.txt").is_file() and (root / "engine.py").is_file():
            return root
    archive = ROOT / ARCHIVE
    if not archive.exists():
        raise RuntimeError(
            "Extract the submission ZIP and run its copy of deploy_ndr_rescue.py."
        )
    dest = ROOT / "NDR-Rescue"
    if dest.exists():
        raise RuntimeError("Choose an empty folder before extracting.")
    with zipfile.ZipFile(archive) as z:
        if sum(x.file_size for x in z.infolist()) > 50_000_000:
            raise RuntimeError("Unexpected archive size")
        for name in z.namelist():
            if (
                not name.startswith("NDR-Rescue/")
                or ".." in name
                or "\\" in name
                or ":" in name
            ):
                raise RuntimeError("Unexpected archive entry")
        if z.read("NDR-Rescue/deploy_ndr_rescue.py").replace(b"\r\n", b"\n") != Path(
            __file__
        ).read_bytes().replace(b"\r\n", b"\n"):
            raise RuntimeError("Use the script from the same release")
        z.extractall(ROOT)
    return dest


def execute(cmd, **kwargs):
    return subprocess.run(list(map(str, cmd)), check=True, **kwargs)


def isolated(root):
    """Bootstrap once. Leave the system Python and the user's PATH alone."""
    dest = root / ".venv"
    python = dest / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if Path(sys.prefix).resolve() == dest.resolve():
        return
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(dest)
    execute(
        [
            python,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-q",
            "-r",
            "requirements-dev.txt",
        ]
    )
    execute([python, "-m", "pip", "check"])
    raise SystemExit(
        subprocess.call(
            [str(python), str(root / "deploy_ndr_rescue.py"), *sys.argv[1:]]
        )
    )


def ensure_browser():
    from playwright.sync_api import sync_playwright

    if os.getenv("BROWSER_PATH") and Path(os.environ["BROWSER_PATH"]).is_file():
        return
    if os.name == "nt":
        for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            for suffix in (
                "Google/Chrome/Application/chrome.exe",
                "Microsoft/Edge/Application/msedge.exe",
            ):
                if os.getenv(base) and (Path(os.environ[base]) / suffix).is_file():
                    os.environ["BROWSER_PATH"] = str(Path(os.environ[base]) / suffix)
                    return
    with sync_playwright() as p:
        if Path(p.chromium.executable_path).is_file():
            os.environ["BROWSER_PATH"] = p.chromium.executable_path
            return
    execute([sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"])


def save(state):
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".pending")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(STATE)
    token = HOME / "operator-token.txt"
    token.write_text(state["ADMIN_TOKEN"], encoding="utf-8")
    os.chmod(token, 0o600)


def settings():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    result = {
        "ADMIN_TOKEN": secrets.token_urlsafe(36),
        "APP_SECRET": secrets.token_urlsafe(48),
        "TMS_API_KEY": os.getenv("TMS_API_KEY", ""),
        "app": "ndr-rescue-" + secrets.token_hex(6),
        "region": "bom",
        "public": False,
    }
    save(result)
    return result


def cli():
    def find():
        path = shutil.which("flyctl") or shutil.which("fly")
        if path:
            return path
        for file in ("flyctl.exe", "fly.exe", "flyctl", "fly"):
            p = Path.home() / ".fly" / "bin" / file
            if p.exists():
                return str(p)

    tool = find()
    if not tool and os.name == "nt":
        if (
            input("Install Fly's official Windows CLI from fly.io? [y/N] ")
            .strip()
            .lower()
            == "y"
        ):
            execute(
                [
                    shutil.which("pwsh") or "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    "$ErrorActionPreference='Stop'; iwr https://fly.io/install.ps1 -useb | iex",
                ]
            )
            tool = find()
    if not tool:
        raise RuntimeError(
            "Install flyctl from https://fly.io/docs/flyctl/install/ and rerun."
        )
    if subprocess.run(
        [tool, "auth", "whoami"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode:
        execute([tool, "auth", "login"])
    return tool


def smoke(url, state, check_tms=True):
    import requests
    from live_tests import new_key, check_live

    if url != "https://" + state["app"] + ".fly.dev":
        raise RuntimeError(
            "Will only send operator credentials to this installation's own HTTPS host."
        )
    c = requests.Session()
    c.headers.update({"Authorization": "Bearer " + state["ADMIN_TOKEN"]})

    def get(path):
        return c.get(url + path, timeout=25, allow_redirects=False)

    def post(path, **kwargs):
        return c.post(url + path, timeout=140, allow_redirects=False, **kwargs)

    def require(cond, msg):
        if not cond:
            raise RuntimeError("Smoke test failed. " + msg)

    for attempt in range(12):
        try:
            r = get("/health")
            if r.status_code == 200 and r.json().get("ok"):
                break
        except (requests.RequestException, ValueError):
            pass
        if attempt < 11:
            time.sleep(5)
    else:
        raise RuntimeError(
            "Health check timed out. Inspect fly status before rerunning."
        )
    require(
        r.json()["public_eval"] == bool(state["public"]), "Unexpected eval visibility"
    )
    require(
        "NDR Rescue" in get("/").text and get("/static/desk.js").status_code == 200,
        "Frontend",
    )
    require(
        requests.get(
            url + "/api/overview", timeout=15, allow_redirects=False
        ).status_code
        == 401,
        "Operator isolation",
    )
    access = requests.post(
        url + "/api/eval/conversations", json={}, timeout=15, allow_redirects=False
    )
    require(
        access.status_code == (422 if state["public"] else 401), "Test hook isolation"
    )
    overview = get("/api/overview")
    require(
        overview.status_code == 200 and overview.json()["polling"], "TMS polling config"
    )
    created = post(
        "/api/demo",
        json={"language": "hi", "reason": "COD_NOT_READY", "brand": "Smoke test"},
    )
    require(created.status_code == 200, "Create private demo")
    i = created.json()["s"]["id"]
    for text in ("ऑनलाइन", "हाँ"):
        ack = post("/api/chat/" + i, json={"text": text})
        require(ack.status_code == 200 and ack.json()["messages"], "Chat flow")
    require(
        get("/api/cases/" + i).json()["s"]["status"] == "resolved", "State readback"
    )
    if check_tms:

        def start(path, **kwargs):
            if state["public"]:
                return requests.post(
                    url + path, timeout=140, allow_redirects=False, **kwargs
                )
            return post(path, **kwargs)

        require(check_live(start, new_key(), limit=1), "Sandbox write and readback")
    # The full 40-page poll can take several minutes. A visible TMS case proves the worker ingested an event.
    for n in range(18):
        if get("/api/overview?workspace=sandbox").json()["total"] > 0:
            break
        if n < 17:
            time.sleep(5)
    else:
        raise RuntimeError(
            "No ingested shipments yet. Check the sandbox key and worker."
        )
    print("Verified URL", url)
    print("Operator token file", HOME / "operator-token.txt")
    print(
        "Public evaluation routes"
        if state["public"]
        else "Private operator access and private evaluation routes"
    )


def deploy(state, opt):
    from live_tests import new_key

    fly = cli()
    app = state["app"]
    if not re.fullmatch("ndr-rescue-[a-f0-9]{12}", app):
        raise RuntimeError("Unexpected saved app name")
    if opt.region:
        if state.get("created") and state["region"] != opt.region:
            raise RuntimeError("Cannot move an existing volume automatically.")
        if not re.fullmatch("[a-z]{3}", opt.region):
            raise RuntimeError("Enter a three-letter region code")
        state["region"] = opt.region
    if (
        opt.public_eval
        and input(
            "Type PUBLIC to allow contest requests without operator login: "
        ).strip()
        != "PUBLIC"
    ):
        raise RuntimeError("Public access cancelled.")
    if (
        input(
            "Fly.io may bill for an always-on Machine and 1 GB volume. Type DEPLOY to proceed: "
        ).strip()
        != "DEPLOY"
    ):
        raise RuntimeError("No cloud changes made.")
    if not state.get("TMS_API_KEY"):
        state["TMS_API_KEY"] = new_key()
        save(state)
    if not state.get("created"):
        execute([fly, "apps", "create", "--name", app, "--org", opt.org, "--yes"])
        state["created"] = True
        save(state)
    volume_list = execute(
        [fly, "volumes", "list", "--json", "-a", app], capture_output=True, text=True
    )
    volumes = json.loads(volume_list.stdout or "[]") or []
    ours = [v for v in volumes if v.get("Name", v.get("name")) == "ndr_data"]
    if not ours:
        if state.get("volume"):
            raise RuntimeError(
                "Recorded volume missing. Restore it before redeploying."
            )
        execute(
            [
                fly,
                "volumes",
                "create",
                "ndr_data",
                "--region",
                state["region"],
                "--size",
                "1",
                "--yes",
                "-a",
                app,
            ]
        )
    elif len(ours) > 1:
        raise RuntimeError("Multiple data volumes require manual review.")
    state["volume"] = True
    save(state)
    env = {k: state[k] for k in ("APP_SECRET", "ADMIN_TOKEN", "TMS_API_KEY")}
    env["PUBLIC_MODE"] = "true" if opt.public_eval else "false"
    for key in (
        "VOICE_ENABLED",
        "TWILIO_ACCOUNT_SID",
        "TWILIO_AUTH_TOKEN",
        "VOICE_CONSENT_NUMBERS",
        "TWILIO_FROM",
        "MESSAGE_INR",
        "CALL_INR",
        "POLL_SECONDS",
        "REMINDER_SECONDS",
        "HANDOFF_SECONDS",
    ):
        if os.environ.get(key):
            env[key] = os.environ[key]
    if any(not re.fullmatch("[!-~]+", v) for v in env.values()):
        raise RuntimeError("Secret has whitespace or an invalid character.")
    secrets_text = "".join(k + "=" + v + "\n" for k, v in env.items())
    execute(
        [fly, "secrets", "import", "-a", app, "--stage"],
        input=secrets_text,
        text=True,
        stdout=subprocess.DEVNULL,
    )
    # Generate a deployment-only config, without any secrets.
    config = Path("fly.local.toml")
    config.write_text(
        'app = "'
        + app
        + '"\n'
        + Path("fly.toml").read_text().replace('"bom"', json.dumps(state["region"])),
        encoding="utf-8",
    )
    execute(
        [
            fly,
            "deploy",
            "--config",
            config,
            "-a",
            app,
            "--remote-only",
            "--ha=false",
            "--strategy",
            "immediate",
            "--yes",
        ]
    )
    state["public"] = opt.public_eval
    save(state)
    url = "https://" + app + ".fly.dev"
    print("Deployed target pending verification", url)
    smoke(url, state)


def main():
    if not ((3, 11) <= sys.version_info[:2] < (3, 15)):
        raise RuntimeError(
            "Install Python 3.12 x64 from python.org and run py -3.12 deploy_ndr_rescue.py"
        )
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--local", action="store_true", help="Start on loopback only")
    commands.add_argument(
        "--check",
        action="store_true",
        help="Install, migrate local DB and run all offline checks only",
    )
    commands.add_argument(
        "--verify", metavar="HTTPS_URL", help="Check the last Fly deployment"
    )
    parser.add_argument("--org", default="personal")
    parser.add_argument("--region")
    parser.add_argument(
        "--public-eval", action="store_true", help="Requires explicit confirmation"
    )
    opt = parser.parse_args()
    root = project()
    os.chdir(root)
    os.umask(0o077)
    isolated(root)
    state = settings()
    if opt.verify:
        return smoke(opt.verify.rstrip("/"), state)
    os.environ.update(
        {k: state[k] for k in ("ADMIN_TOKEN", "APP_SECRET", "TMS_API_KEY")}
    )
    os.environ.update(
        DB_PATH=str(HOME / "rescue.db"),
        PUBLIC_MODE="false",
        ENABLE_EVAL="true",
        BIND="127.0.0.1",
        SECURE_COOKIES="false",
        PORT="8000",
    )
    from storage import database

    database(os.environ["DB_PATH"])
    ensure_browser()
    execute([sys.executable, "run_tests.py"])
    if opt.check:
        print("Local setup verified. No cloud changes.")
        return
    if opt.local:
        print("Local test URL http://127.0.0.1:8000", flush=True)
        print("Operator token file", HOME / "operator-token.txt", flush=True)
        return execute([sys.executable, "server.py"])
    deploy(state, opt)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(
            "Step failed ("
            + Path(str(e.cmd[0])).name
            + "). See output above. Rerun after correcting the issue."
        )
    except (RuntimeError, FileNotFoundError) as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit("Cancelled")
    except Exception as e:
        sys.exit(
            "Setup stopped safely: "
            + type(e).__name__
            + ". Check network access, account and saved configuration, then rerun."
        )
