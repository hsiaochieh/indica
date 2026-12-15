"""NetworkManager through nmcli.

nmcli is used rather than the D-Bus API to keep dependencies small; every call goes through a
``Runner`` so tests can replay recorded output.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..errors import ApiError
from .run import Result, Runner

HOTSPOT = "indica-hotspot"
WIFI_TYPE = "802-11-wireless"
ETHERNET_TYPE = "802-3-ethernet"


def split_terse(line: str) -> list[str]:
    """Split one line of `nmcli -t` output: fields are separated by ':', and ':' and '\\' inside
    values are escaped with a backslash."""
    fields, current, escaped = [], [], False
    for ch in line:
        if escaped:
            current.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(ch)
    fields.append("".join(current))
    return fields


def parse_fields(text: str) -> dict[str, str]:
    """Parse `nmcli -t -f a,b connection show X` / `device show X` output: one `key:value` per line."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            values[key] = value
    return values


@dataclass
class Conn:
    name: str
    uuid: str
    type: str
    device: str
    active: bool


@dataclass
class ScanResult:
    ssid: str
    signal: int
    secure: bool
    in_use: bool


@dataclass
class DeviceIp:
    address: str | None
    prefix: int | None
    gateway: str | None


def connect_error(result: Result, ssid: str) -> ApiError:
    """Turn an nmcli failure into an API error the UI can translate."""
    text = (result.err + result.out).lower()
    if "no network with ssid" in text:
        return ApiError("network.not_found", 404, ssid=ssid)
    if "secrets were required" in text or "no secrets" in text or "authentication" in text:
        return ApiError("network.auth_failed", 401, ssid=ssid)
    if "psk" in text and "invalid" in text:
        return ApiError("network.password_too_short", min=8)
    return ApiError("network.connect_failed", 502, detail=result.err.strip()[:200])


class NetworkManager:
    def __init__(self, runner: Runner, wifi_device: str = "wlan0") -> None:
        self.run = runner
        self.wifi_device = wifi_device

    async def nmcli(self, *args: str, timeout: float = 45.0) -> Result:
        return await self.run("nmcli", *args, timeout=timeout)

    async def check(self, *args: str, timeout: float = 45.0) -> Result:
        result = await self.nmcli(*args, timeout=timeout)
        if not result.ok:
            raise ApiError("network.command_failed", 502, detail=result.err.strip()[:200])
        return result

    # --- reading --------------------------------------------------------------------------

    async def connections(self) -> list[Conn]:
        result = await self.nmcli("-t", "-f", "NAME,UUID,TYPE,DEVICE,ACTIVE", "connection", "show")
        conns = []
        for line in result.out.splitlines():
            f = split_terse(line)
            if len(f) >= 5:
                conns.append(Conn(f[0], f[1], f[2], f[3], f[4] == "yes"))
        return conns

    async def details(self, uuid: str, *fields: str, secrets: bool = False) -> dict[str, str]:
        args = ["-t", "-f", ",".join(fields)]
        if secrets:
            args.insert(0, "-s")
        result = await self.nmcli(*args, "connection", "show", uuid)
        return parse_fields(result.out) if result.ok else {}

    async def device_states(self) -> dict[str, str]:
        result = await self.nmcli("-t", "-f", "DEVICE,STATE", "device")
        return {f[0]: f[1] for f in map(split_terse, result.out.splitlines()) if len(f) >= 2}

    async def device_ip(self, device: str) -> DeviceIp:
        result = await self.nmcli("-t", "-f", "IP4.ADDRESS,IP4.GATEWAY", "device", "show", device)
        values = parse_fields(result.out)
        cidr = next((v for k, v in values.items() if k.startswith("IP4.ADDRESS")), "")
        address, _, prefix = cidr.partition("/")
        gateway = values.get("IP4.GATEWAY") or None
        return DeviceIp(
            address or None,
            int(prefix) if prefix.isdigit() else None,
            gateway if gateway and gateway != "--" else None,
        )

    async def scan_results(self) -> list[ScanResult]:
        result = await self.nmcli(
            "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "no"
        )
        best: dict[str, ScanResult] = {}
        for line in result.out.splitlines():
            f = split_terse(line)
            if len(f) < 4 or not f[1]:
                continue
            item = ScanResult(
                ssid=f[1], signal=int(f[2] or 0), secure=f[3] not in ("", "--"), in_use=f[0] == "*"
            )
            current = best.get(item.ssid)
            if current is None or item.in_use or (item.signal > current.signal and not current.in_use):
                best[item.ssid] = item
        return sorted(best.values(), key=lambda r: -r.signal)

    async def rescan(self) -> None:
        # "Scanning not allowed immediately following previous scan" is harmless; ignore failures.
        await self.nmcli("device", "wifi", "rescan", "ifname", self.wifi_device)

    async def saved_wifi(self) -> dict[str, str]:
        """SSID -> connection UUID for saved Wi-Fi client networks (not the hotspot)."""
        saved: dict[str, str] = {}
        for conn in await self.connections():
            if conn.type != WIFI_TYPE or conn.name == HOTSPOT:
                continue
            d = await self.details(conn.uuid, "802-11-wireless.ssid", "802-11-wireless.mode")
            if d.get("802-11-wireless.mode", "infrastructure") in ("infrastructure", ""):
                saved.setdefault(d.get("802-11-wireless.ssid") or conn.name, conn.uuid)
        return saved

    # --- changing -------------------------------------------------------------------------

    async def connect(self, ssid: str, password: str | None, autoconnect: bool) -> None:
        saved = (await self.saved_wifi()).get(ssid)
        if saved:
            if password is not None:
                await self.check(
                    "connection", "modify", saved, "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password
                )
            result = await self.nmcli("connection", "up", saved)
            uuid = saved
        else:
            # The password is passed as an argument, visible to local processes for a moment;
            # acceptable on a single-user appliance.
            args = ["device", "wifi", "connect", ssid, "ifname", self.wifi_device]
            if password:
                args += ["password", password]
            result = await self.nmcli(*args)
            uuid = (await self.saved_wifi()).get(ssid)
            if not result.ok and uuid:
                await self.nmcli("connection", "delete", uuid)  # don't keep a profile that failed
        if not result.ok:
            raise connect_error(result, ssid)
        if uuid and not autoconnect:
            await self.nmcli("connection", "modify", uuid, "connection.autoconnect", "no")

    async def down(self, uuid: str) -> None:
        await self.check("connection", "down", uuid)

    async def delete(self, uuid: str) -> None:
        await self.check("connection", "delete", uuid)

    async def set_ipv4(
        self,
        uuid: str,
        method: str,
        address: str | None,
        prefix: int | None,
        gateway: str | None,
        dns: list[str],
    ) -> None:
        if method == "manual":
            args = [
                "ipv4.method",
                "manual",
                "ipv4.addresses",
                f"{address}/{prefix}",
                "ipv4.gateway",
                gateway or "",
                "ipv4.dns",
                ",".join(dns),
            ]
        else:
            args = ["ipv4.method", "auto", "ipv4.addresses", "", "ipv4.gateway", "", "ipv4.dns", ""]
        await self.check("connection", "modify", uuid, *args)
        await self.check("connection", "up", uuid)

    async def hotspot_uuid(self) -> str | None:
        return next((c.uuid for c in await self.connections() if c.name == HOTSPOT), None)

    async def start_hotspot(self, ssid: str, password: str) -> None:
        uuid = await self.hotspot_uuid()
        if uuid:
            await self.check(
                "connection", "modify", uuid, "802-11-wireless.ssid", ssid, "wifi-sec.psk", password
            )
            await self.check("connection", "up", uuid)
        else:
            await self.check(
                "device",
                "wifi",
                "hotspot",
                "ifname",
                self.wifi_device,
                "con-name",
                HOTSPOT,
                "ssid",
                ssid,
                "password",
                password,
            )
            uuid = await self.hotspot_uuid()
            if uuid:
                await self.nmcli("connection", "modify", uuid, "connection.autoconnect", "no")

    async def recent_wifi(self) -> list[str]:
        """UUIDs of saved Wi-Fi client networks, most recently used first."""
        saved = set((await self.saved_wifi()).values())
        result = await self.nmcli("-t", "-f", "UUID,TIMESTAMP", "connection", "show")
        stamps = {f[0]: int(f[1] or 0) for f in map(split_terse, result.out.splitlines()) if len(f) >= 2}
        return sorted(saved, key=lambda uuid: -stamps.get(uuid, 0))

    async def stop_hotspot(self) -> None:
        uuid = await self.hotspot_uuid()
        if uuid:
            await self.nmcli("connection", "down", uuid)
        # Rejoin the most recently used saved network. Not `nmcli device connect`: that also
        # considers profiles that are not set to autoconnect, and would pick the hotspot again.
        for saved in (await self.recent_wifi())[:3]:
            if (await self.nmcli("connection", "up", saved)).ok:
                return

    async def update_hotspot_profile(self, ssid: str, password: str) -> None:
        uuid = await self.hotspot_uuid()
        if uuid:
            await self.check(
                "connection", "modify", uuid, "802-11-wireless.ssid", ssid, "wifi-sec.psk", password
            )
