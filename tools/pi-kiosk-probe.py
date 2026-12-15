"""Inspect the kiosk on the Pi through Chromium's DevTools port (127.0.0.1:9222, opened when
/etc/indica/display.conf has INDICA_KIOSK_DEVTOOLS=1, as tools/pi-dev-deploy.sh sets it).

Prints viewport and screen metrics and saves a screenshot of what Chromium renders.
Runs on the Pi with the backend's virtualenv (which has `websockets`):

    scp tools/pi-kiosk-probe.py hct@pi:
    ssh hct@pi /opt/indica/venv/bin/python pi-kiosk-probe.py /tmp/kiosk.png
"""

from __future__ import annotations

import asyncio
import base64
import itertools
import json
import sys
import urllib.request

import websockets

METRICS = """(() => {
  const html = document.documentElement;
  const widest = [...document.querySelectorAll('body *')]
    .map(el => ({ el, r: el.getBoundingClientRect() }))
    .filter(x => x.r.right > window.innerWidth + 0.5)
    .slice(0, 5)
    .map(x => `${x.el.tagName.toLowerCase()}.${[...x.el.classList].slice(0, 3).join('.')} right=${Math.round(x.r.right)}`);
  return {
    url: location.href,
    inner: [innerWidth, innerHeight],
    outer: [outerWidth, outerHeight],
    screen: [screen.width, screen.height],
    availScreen: [screen.availWidth, screen.availHeight],
    dpr: devicePixelRatio,
    visualViewport: [visualViewport.width, visualViewport.height, visualViewport.scale],
    scrollWidth: html.scrollWidth,
    kioskAttr: html.hasAttribute('data-kiosk'),
    bodyCursor: getComputedStyle(document.body).cursor,
    overflowingElements: widest,
  };
})()"""


async def main(out: str) -> None:
    pages = json.load(urllib.request.urlopen("http://127.0.0.1:9222/json"))
    page = next(p for p in pages if p["type"] == "page")
    ids = itertools.count(1)
    async with websockets.connect(page["webSocketDebuggerUrl"], max_size=50_000_000) as ws:

        async def call(method: str, **params):
            msg_id = next(ids)
            await ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
            while True:
                reply = json.loads(await ws.recv())
                if reply.get("id") == msg_id:
                    return reply.get("result", reply)

        metrics = await call("Runtime.evaluate", expression=METRICS, returnByValue=True)
        print(json.dumps(metrics["result"]["value"], indent=2))
        shot = await call("Page.captureScreenshot", format="png")
        with open(out, "wb") as f:
            f.write(base64.b64decode(shot["data"]))
        print(f"screenshot: {out}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/kiosk.png"))
