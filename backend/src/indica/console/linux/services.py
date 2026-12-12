"""Service health: systemd unit state plus a functional probe of each service."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import UTC, datetime

from ..models import Phd2AppState, Service, ServiceDetail, ServiceId, ServiceState
from .run import Runner

UNITS = {
    ServiceId.PHD2: "indica-phd2.service",
    ServiceId.INDI: "indica-indi.service",
    ServiceId.WEB: "indica-web.service",
}
PACKAGES = {ServiceId.PHD2: "phd2", ServiceId.INDI: "indi-bin", ServiceId.WEB: "indica-server"}


def parse_show(text: str) -> dict[str, str]:
    """Parse `systemctl show` output (KEY=value lines)."""
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


def unit_state(props: dict[str, str]) -> ServiceState | None:
    """Map systemd states to service states; None if the unit is not installed."""
    if props.get("LoadState") in ("not-found", "masked", ""):
        return None
    active = props.get("ActiveState", "inactive")
    if active == "active":
        return ServiceState.RUNNING
    if active in ("activating", "reloading"):
        return ServiceState.STARTING
    if active == "failed":
        return ServiceState.FAILED
    return ServiceState.STOPPED


def parse_since(props: dict[str, str]) -> datetime:
    value = props.get("StateChangeTimestamp", "")
    if value.startswith("@"):
        return datetime.fromtimestamp(int(value[1:]), UTC)
    return datetime.now(UTC)


async def probe_phd2(host: str = "127.0.0.1", port: int = 4400, timeout: float = 2.0) -> Phd2AppState | None:
    """PHD2 sends Version and AppState events when a client connects."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    except (OSError, TimeoutError):
        return None
    try:
        async with asyncio.timeout(timeout):
            while line := await reader.readline():
                event = json.loads(line)
                if event.get("Event") == "AppState":
                    state = event.get("State")
                    return Phd2AppState(state) if state in Phd2AppState._value2member_map_ else None
    except (TimeoutError, ValueError, OSError):
        return None
    finally:
        writer.close()
    return None


_DEVICE = re.compile(rb'<def\w+Vector[^>]*device="([^"]+)"')


async def probe_indi(host: str = "127.0.0.1", port: int = 7624, timeout: float = 2.0) -> int | None:
    """Ask indiserver for its properties; return the number of devices that answered."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    except (OSError, TimeoutError):
        return None
    devices: set[bytes] = set()
    try:
        writer.write(b'<getProperties version="1.7"/>\n')
        await writer.drain()
        async with asyncio.timeout(timeout):
            while chunk := await reader.read(65536):
                devices.update(_DEVICE.findall(chunk))
    except TimeoutError:
        pass
    except OSError:
        return None
    finally:
        writer.close()
    return len(devices)


class ServiceMonitor:
    def __init__(self, runner: Runner) -> None:
        self.run = runner

    async def installed(self, service: ServiceId) -> bool:
        result = await self.run("systemctl", "show", "--property=LoadState", UNITS[service])
        return unit_state(parse_show(result.out) | {"ActiveState": "inactive"}) is not None

    async def version(self, service: ServiceId) -> str | None:
        result = await self.run("dpkg-query", "-W", "-f=${Version}", PACKAGES[service])
        return result.out.strip() or None if result.ok else None

    async def check(self, service: ServiceId, version: str) -> Service:
        unit = UNITS[service]
        show = await self.run(
            "systemctl",
            "show",
            "--timestamp=unix",
            "--property=LoadState,ActiveState,SubState,StateChangeTimestamp",
            unit,
        )
        props = parse_show(show.out)
        state = unit_state(props)
        detail = ServiceDetail()
        log_tail: list[str] = []
        if state is None:
            # Not installed yet (development, or before the installer has run).
            return Service(
                id=service,
                installed=False,
                state=ServiceState.STOPPED,
                since=datetime.now(UTC),
                version=version,
                detail=detail,
            )
        if state == ServiceState.RUNNING:
            if service == ServiceId.PHD2:
                app_state = await probe_phd2()
                if app_state is None:
                    state = ServiceState.DEGRADED
                detail = ServiceDetail(phd2_state=app_state)
            elif service == ServiceId.INDI:
                devices = await probe_indi()
                if devices is None:
                    state = ServiceState.DEGRADED
                detail = ServiceDetail(drivers_running=devices)
        journal = await self.run("journalctl", "--no-pager", "-o", "cat", "-n", "3", "-u", unit)
        if journal.ok:
            log_tail = [line for line in journal.out.splitlines() if line.strip()][-3:]
        return Service(
            id=service,
            state=state,
            since=parse_since(props),
            version=version,
            detail=detail,
            log_tail=log_tail,
        )
