"""Screenshots and smoke checks of the console UI against the dev stack.

Run with the dev stack up (`docker compose up`):

    docker run --rm --network indica_default -v "$PWD:/work" -w /work \
        mcr.microsoft.com/playwright/python:v1.58.0-noble \
        sh -c "pip install -q --break-system-packages playwright==1.58.0 && python tools/console_screenshots.py"

Writes PNGs to test-results/console/ and exits non-zero if a smoke check fails.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

BASE = os.environ.get("CONSOLE_URL", "http://console:5173")
API = os.environ.get("CONSOLE_API", "http://console-api:8081")
OUT = Path("test-results/console")


def api(method: str, path: str, body: dict | None = None) -> None:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}/api{path}", data=data, method=method,
                                 headers={"content-type": "application/json"})
    urllib.request.urlopen(req).read()


def shot(page: Page, name: str) -> None:
    page.wait_for_timeout(400)
    page.screenshot(path=OUT / f"{name}.png")
    print(f"  {name}.png")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    api("PATCH", "/display", {"theme": "dark", "language": "en", "timeoutS": 0})
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 480, "height": 800}, device_scale_factor=1)
        page.on("pageerror", lambda e: failures.append(f"page error: {e}"))

        print("dark, English")
        page.goto(f"{BASE}/status")
        expect(page.get_by_text("INDI server")).to_be_visible()
        shot(page, "01-status")

        page.get_by_role("button", name="Restart").first.click()
        try:
            expect(page.get_by_text("Failed")).to_have_count(0, timeout=8000)
        except AssertionError:
            failures.append("INDI did not come back after Restart")
        page.get_by_role("button", name="PHD2").click()
        shot(page, "02-status-restarted-phd2-expanded")

        page.get_by_role("link", name="Network").click()
        expect(page.get_by_text("Wi-Fi networks")).to_be_visible()
        shot(page, "03-network")

        page.get_by_role("button", name="Observatory").click()
        expect(page.get_by_role("textbox", name="Password")).to_be_visible()
        for key in "wrongpass":
            page.get_by_role("button", name=key, exact=True).first.click()
        shot(page, "04-wifi-connect-keyboard")
        page.get_by_role("button", name="Connect", exact=True).click()
        try:
            expect(page.get_by_role("alert")).to_contain_text("Wrong password", timeout=8000)
        except AssertionError:
            failures.append("wrong Wi-Fi password was not reported")
        shot(page, "05-wifi-wrong-password")

        page.goto(f"{BASE}/network/ip/wifi:HomeWiFi")
        page.get_by_role("radio", name="Static").click()
        page.get_by_role("textbox", name="IP address").click()
        shot(page, "06-ip-static-keypad")

        page.goto(f"{BASE}/network/hotspot")
        shot(page, "07-hotspot")

        page.goto(f"{BASE}/display")
        shot(page, "08-display")

        page.goto(f"{BASE}/system")
        expect(page.get_by_text("Raspberry Pi 5")).to_be_visible()
        shot(page, "09-system")

        page.goto(f"{BASE}/system/releases")
        page.get_by_role("button", name="Install 0.2.0").click()
        page.get_by_role("button", name="Install", exact=True).click()
        try:
            expect(page.get_by_text("PHD2 is busy")).to_be_visible(timeout=5000)
        except AssertionError:
            failures.append("update while guiding did not warn")
        shot(page, "10-update-busy")
        page.get_by_role("button", name="Update anyway").click()
        page.wait_for_url("**/system/job/**")
        try:
            expect(page.get_by_role("button", name="Done")).to_be_visible(timeout=15000)
        except AssertionError:
            failures.append("update job did not finish")
        shot(page, "11-update-done")

        page.goto(f"{BASE}/system/reset")
        shot(page, "12-factory-reset")

        print("red theme")
        page.goto(f"{BASE}/status")
        page.get_by_role("button", name="Night mode").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "red")
        shot(page, "13-status-red")
        page.goto(f"{BASE}/network")
        shot(page, "14-network-red")
        page.get_by_role("button", name="Night mode").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")

        print("light theme, Traditional Chinese")
        api("PATCH", "/display", {"theme": "light", "language": "zh-TW"})
        page.goto(f"{BASE}/status")
        expect(page.get_by_text("INDI 伺服器")).to_be_visible()
        shot(page, "15-status-light-zh")
        page.goto(f"{BASE}/system")
        shot(page, "16-system-light-zh")
        page.goto(f"{BASE}/network/wifi/Observatory")
        shot(page, "17-wifi-connect-zh")

        print("3.5-inch screen (320 x 480)")
        api("PATCH", "/display", {"theme": "dark", "language": "en"})
        small = browser.new_page(viewport={"width": 320, "height": 480})
        small.goto(f"{BASE}/status")
        expect(small.get_by_text("INDI server")).to_be_visible()
        shot(small, "18-status-320")
        small.goto(f"{BASE}/network/wifi/Observatory")
        shot(small, "19-keyboard-320")

        browser.close()

    api("PATCH", "/display", {"theme": "dark", "language": "en", "timeoutS": 300})
    for f in failures:
        print(f"FAIL: {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
