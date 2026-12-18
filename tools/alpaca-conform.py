#!/usr/bin/env python3
"""Test Indica's Alpaca devices with ASCOM ConformU (in Docker: tools/conformu/Dockerfile).

    tools/alpaca-conform.py 192.168.1.104                 # every device the Pi serves
    tools/alpaca-conform.py 192.168.1.104 focuser/0       # one device
    tools/alpaca-conform.py --protocol-only 192.168.1.104

For each device it runs two ConformU checks:
  - alpacaprotocol: the HTTP layer (parameters, casing, transaction ids, error responses)
  - conformance:    the ASCOM interface (every member, values, errors, response times)
Logs and results go to test-results/alpaca/<time>/; a summary is printed at the end.
Exits 1 if any check reports errors.

Conformance moves mounts and focusers and takes exposures. Devices whose names do not contain
"Simulator" are refused unless --real-gear is given: then the mount must be free to slew.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
IMAGE = "indica-conformu"
SUMMARY = re.compile(r"Found (\d+) errors?, (\d+) issues?")


def devices(base: str) -> list[dict]:
    url = f"{base}/management/v1/configureddevices?ClientID=1&ClientTransactionID=1"
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.load(resp)["Value"]


def conformu(args: list[str], out: Path) -> subprocess.CompletedProcess[str]:
    cmd = [
        "docker", "run", "--rm",
        "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
        "-v", f"{out}:/out", IMAGE, *args,
    ]  # fmt: skip
    return subprocess.run(cmd, capture_output=True, text=True)


def protocol(uri: str, name: str, out: Path) -> tuple[int | None, int | None]:
    """ConformU writes no results file for this check, and exits 1 even when it is clean, so the
    counts come from its summary line."""
    result = conformu(["alpacaprotocol", uri, "-n", f"/out/{name}-protocol.log"], out)
    (out / f"{name}-protocol.txt").write_text(result.stdout + result.stderr)
    found = SUMMARY.findall(result.stdout)
    return (int(found[-1][0]), int(found[-1][1])) if found else (None, None)


def conformance(uri: str, name: str, out: Path) -> tuple[int | None, int | None]:
    log, res = f"{name}-conformance.log", f"{name}-conformance.json"
    result = conformu(["conformance", uri, "-n", f"/out/{log}", "-r", f"/out/{res}"], out)
    (out / f"{name}-conformance.txt").write_text(result.stdout + result.stderr)
    try:
        data = json.loads((out / res).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None, None
    return data.get("ErrorCount"), data.get("IssueCount")


def fmt(counts: tuple[int | None, int | None]) -> str:
    errors, issues = counts
    return "did not finish" if errors is None else f"{errors} errors, {issues} issues"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("host", help="the Pi, e.g. 192.168.1.104 or 192.168.1.104:11111")
    parser.add_argument("devices", nargs="*", help="only these, e.g. telescope/0 camera/0")
    parser.add_argument("--protocol-only", action="store_true", help="skip the interface conformance check")
    parser.add_argument("--real-gear", action="store_true", help="allow devices that are not simulators")
    args = parser.parse_args()

    base = f"http://{args.host if ':' in args.host else args.host + ':11111'}"
    found = devices(base)
    selected = [
        d for d in found
        if not args.devices or f"{d['DeviceType'].lower()}/{d['DeviceNumber']}" in args.devices
    ]  # fmt: skip
    if not selected:
        print(
            "No matching Alpaca devices. Served:",
            ", ".join(f"{d['DeviceType'].lower()}/{d['DeviceNumber']} ({d['DeviceName']})" for d in found),
        )
        return 2
    real = [d["DeviceName"] for d in selected if "simulator" not in d["DeviceName"].lower()]
    if real and not args.real_gear and not args.protocol_only:
        print(f"Refusing: {', '.join(real)} may be real gear, and conformance moves it.")
        print("Use --protocol-only, or --real-gear with the mount free to slew.")
        return 2

    print("Building the ConformU image (cached after the first time)")
    subprocess.run(["docker", "build", "-q", "-t", IMAGE, str(REPO / "tools/conformu")],
                   check=True, stdout=subprocess.DEVNULL)  # fmt: skip
    out = REPO / "test-results/alpaca" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)

    rows, failed = [], False
    for d in selected:
        kind, number = d["DeviceType"].lower(), d["DeviceNumber"]
        name, uri = f"{kind}-{number}", f"{base}/api/v1/{kind}/{number}"
        print(f"==> {kind}/{number} ({d['DeviceName']}): protocol", flush=True)
        prot = protocol(uri, name, out)
        conf: tuple[int | None, int | None] = (0, 0)
        if not args.protocol_only:
            print(f"==> {kind}/{number} ({d['DeviceName']}): conformance", flush=True)
            conf = conformance(uri, name, out)
        rows.append((f"{kind}/{number}", d["DeviceName"], fmt(prot),
                     "skipped" if args.protocol_only else fmt(conf)))  # fmt: skip
        failed |= any(c is None or c > 0 for c in (prot[0], conf[0]))

    print(f"\nResults in {out.relative_to(REPO)}/\n")
    table = [("Device", "Name", "Protocol", "Conformance"), *rows]
    widths = [max(len(r[i]) for r in table) for i in range(4)]
    for row in table:
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
