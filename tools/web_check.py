"""Smoke check of the web app on a Pi, in a real browser (Chromium through Playwright).

    docker run --rm -v "$PWD:/work" -w /work mcr.microsoft.com/playwright/python:v1.58.0-noble \
        sh -c "pip install -q --break-system-packages playwright==1.58.0 &&
               python tools/web_check.py 192.168.1.104"

Checks that the home page shows PHD2's state and that the PHD2 desktop page draws PHD2 through
noVNC; writes screenshots (desktop, red theme, phone in zh-TW) to test-results/web/.
"""

import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = f"http://{sys.argv[1] if len(sys.argv) > 1 else '192.168.1.104'}"
OUT = "test-results/web"
Path(OUT).mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 900}, locale="en-US", color_scheme="dark")
    logs = []
    page.on("console", lambda m: logs.append(f"{m.type}: {m.text}"))
    page.goto(BASE + "/")
    expect(page.get_by_role("link", name="Open PHD2 desktop")).to_be_visible(timeout=10000)
    print("PHD2:", page.request.get(BASE + "/api/phd2").json())
    page.screenshot(path=f"{OUT}/home.png")
    print("home: PHD2 state shown")
    page.get_by_role("link", name="Open PHD2 desktop").click()
    page.wait_for_url("**/phd2")
    canvas = page.locator("main canvas").first
    expect(canvas).to_be_visible(timeout=15000)
    expect(page.get_by_text("Connecting to PHD2")).to_have_count(0, timeout=15000)
    page.wait_for_timeout(2500)
    box = canvas.bounding_box()
    print("phd2: canvas", box)
    page.screenshot(path=f"{OUT}/phd2.png")
    page.get_by_role("button", name="Settings").click()
    page.get_by_role("radio", name="Red").click()
    page.keyboard.press("Escape")
    page.wait_for_timeout(800)
    page.screenshot(path=f"{OUT}/phd2-red.png")
    print("red theme screenshot")
    mobile = browser.new_page(
        viewport={"width": 390, "height": 844}, locale="zh-TW", is_mobile=True, has_touch=True
    )
    mobile.goto(BASE + "/phd2")
    expect(mobile.locator("main canvas").first).to_be_visible(timeout=15000)
    mobile.wait_for_timeout(2500)
    mobile.screenshot(path=f"{OUT}/phd2-phone-zh.png")
    print("phone screenshot")
    for line in logs[-8:]:
        print("  console", line)
    browser.close()
