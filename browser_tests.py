"""Exercise the shipped files against two successive uvicorn processes using a temporary DB."""

import os, socket, secrets, sys, subprocess, time, tempfile
from pathlib import Path
from contextlib import contextmanager
from playwright.sync_api import sync_playwright, expect
import requests
from live_tests import slots


@contextmanager
def running(env, url):
    proc = subprocess.Popen(
        [sys.executable, "server.py"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        c = requests.Session()
        c.trust_env = False
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError("Local server stopped")
            try:
                if c.get(url + "/health", timeout=1).json()["ok"]:
                    break
            except requests.RequestException:
                pass
            time.sleep(0.1)
        else:
            raise TimeoutError("Server startup failed")
        yield c
    finally:
        proc.terminate()
        proc.wait(timeout=20)


def check(browser, url):
    with tempfile.TemporaryDirectory() as temp:
        token = secrets.token_urlsafe(32)
        env = dict(
            os.environ,
            APP_SECRET=secrets.token_urlsafe(40),
            ADMIN_TOKEN=token,
            ENABLE_EVAL="true",
            PUBLIC_MODE="false",
            SECURE_COOKIES="false",
            DB_PATH=str(Path(temp) / "test.db"),
            TMS_API_KEY="",
            PORT=url.split(":")[-1],
            BIND="127.0.0.1",
            VOICE_ENABLED="false",
        )
        with running(env, url) as http:
            assert (
                http.get(url + "/api/list").status_code == 401
                and http.post(url + "/api/eval/conversations", json={}).status_code
                == 401
            )
            desktop = browser.new_context(viewport={"width": 1366, "height": 820})
            page = desktop.new_page()
            errors = []
            page.on("pageerror", lambda err: errors.append(err.name))
            page.set_default_timeout(6000)
            page.goto(url)
            page.fill("#token", "invalid")
            page.click("#login button")
            expect(page.locator("#error")).to_contain_text("Invalid operator token")
            expect(page.locator("#desk")).to_be_hidden()
            page.fill("#token", token)
            page.click("#login button")
            page.click("#options summary")
            page.fill("#demoName", "Anita Demo")
            page.click("#options summary")
            page.click("#create")
            expect(page.locator("#title")).to_contain_text("DEMO-")
            awb = page.inner_text("#title").split(" · ")[-1]
            page.fill("#text", slots() + " afternoon")
            page.click("#form button")
            expect(page.locator("#chat")).to_contain_text("confirm")
            page.fill("#text", "yes")
            page.click("#form button")
            expect(page.locator("#timeline")).to_contain_text("reattempt")
            page.reload()
            page.fill("#search", "Anita")
            expect(page.locator("#list button")).to_contain_text("Anita Demo")
            page.select_option("#filter", "resolved")
            page.locator("#list button").first.click()
            expect(page.locator("#title")).to_contain_text(awb)
            expect(page.locator("#chat")).to_contain_text("Confirmed")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            print("PASS desktop sign in, demo reschedule, timeline, filter and refresh")
            page.click('[data-page="analytics"]')
            expect(page.locator("#basis")).to_contain_text("Demo simulations")
            expect(page.locator("#metrics")).to_contain_text("100%")
            page.select_option("#workspace", "sandbox")
            expect(page.locator("#basis")).to_contain_text("0 cases")
            page.select_option("#workspace", "demo")
            page.click('[data-page="inbox"]')
            page.select_option("#language", "ta")
            page.click("#create")
            expect(page.locator("#chat")).to_contain_text("வணக்கம்")
            page.click("#take")
            page.fill("#operator", "Can we help?")
            page.click("#reply button")
            expect(page.locator("#chat")).to_contain_text("Can we help?")
            with page.expect_popup() as popup:
                page.click("#link")
            tab = popup.value
            tab.wait_for_url("**/#chat=*", timeout=7000)
            tab.wait_for_load_state()
            link = tab.url
            tab.close()
            mobile = browser.new_context(
                viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True
            )
            phone = mobile.new_page()
            phone.set_default_timeout(7000)
            phone.goto(link)
            expect(phone.locator("#chat")).to_contain_text("Can we help?")
            expect(phone.locator("#desk")).not_to_be_visible()
            phone.fill("#text", "<b>hello</b>")
            phone.click("#form button")
            expect(phone.locator("#chat")).to_contain_text("<b>hello</b>")
            assert phone.locator("#chat b").count() == 0
            assert phone.evaluate("document.documentElement.scrollWidth<=innerWidth")
            phone.fill("#text", "STOP")
            phone.click("#form button")
            expect(phone.locator("#form")).to_be_hidden()
            phone.reload()
            expect(phone.locator("#info")).to_contain_text("opt_out")
            assert not errors
            print("PASS mobile private link, Tamil, takeover, safe rendering and STOP")
            page.set_viewport_size({"width": 360, "height": 780})
            page.reload()
            expect(page.locator("#list button")).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.click("[data-page=settings]")
            page.select_option("#tone", "direct")
            page.click("#config button")
            expect(page.locator("#saved")).to_contain_text("Rules saved")
            page.click("[data-page=inbox]")
            page.locator("#list button").first.click()
            expect(page.locator("#thread")).to_be_visible()
            page.click("#back")
            expect(page.locator("#queue")).to_be_visible()
            page.click("#profile summary")
            page.click("#logout")
            expect(page.locator("#auth")).to_be_visible()
            print("PASS mobile operations, brand rules and logout")
            page.set_viewport_size({"width": 820, "height": 1080})
            page.fill("#token", token)
            page.click("#login button")
            expect(page.locator("#list button")).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            print("PASS tablet layout and reauthentication")
        with running(env, url) as http:
            res = http.get(
                url + "/api/overview", headers={"Authorization": "Bearer " + token}
            ).json()
            assert res["total"] == 2 and res["metrics"]["rescued"] == 1
            phone.reload()
            expect(phone.locator("#info")).to_contain_text("opt_out")
            print("PASS fresh process retained encrypted data and STOP")
        desktop.close()
        mobile.close()


def main():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(s.getsockname()[1])
    with sync_playwright() as p:
        # An empty executable_path makes Playwright try to launch the current folder.
        path = os.getenv("BROWSER_PATH", "").strip() or None
        browser = p.chromium.launch(executable_path=path, headless=True)
        try:
            check(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
