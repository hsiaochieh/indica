from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from indica.console.errors import ApiError
from indica.console.events import EventBus
from indica.console.linux import stations
from indica.console.linux.backend import LinuxBackend, _find_wayland_display
from indica.console.linux.nm import split_terse
from indica.console.linux.run import Result
from indica.console.linux.services import ServiceMonitor, parse_show, unit_state
from indica.console.linux.sysinfo import Backlight, SysInfo
from indica.console.linux.wake import input_devices
from indica.console.models import (
    ConnectRequest,
    DisplayUpdate,
    HotspotUpdate,
    Ipv4Config,
    ServiceId,
    ServiceState,
)
from indica.console.store import StateStore

REAL_PTR_QUERY = stations._ptr_query  # captured before the no_dns fixture replaces it
HOME_UUID = "11111111-aaaa-bbbb-cccc-000000000001"
HOT_UUID = "22222222-aaaa-bbbb-cccc-000000000002"
STATION_DUMP = """Station 3c:22:fb:12:34:56 (on wlan0)
	inactive time:	1200 ms
	rx bytes:	123456
	signal:  	-48 [-50, -51] dBm
	connected time:	312 seconds
Station a4:83:e7:9a:bc:de (on wlan0)
	signal:  	-71 dBm
	connected time:	45 seconds
"""


class FakePi:
    """Answers nmcli, systemctl, dpkg-query and journalctl like a Pi on its home Wi-Fi."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.conns = [["netplan-wlan0-Home", HOME_UUID, "802-11-wireless", "wlan0", "yes"]]
        self.ssids = {HOME_UUID: "Home:Net"}
        self.ipv4 = {
            HOME_UUID: {"ipv4.method": "auto", "ipv4.addresses": "", "ipv4.gateway": "", "ipv4.dns": ""}
        }
        self.connect_error = ""
        self.units = {"indica-indi.service": ("loaded", "failed")}

    def conn_line(self, c: list[str]) -> str:
        return ":".join(x.replace(":", "\\:") for x in c)

    async def __call__(self, *args: str, timeout: float = 20.0) -> Result:
        self.calls.append(args)
        a = list(args)
        if a[0] == "dpkg-query":
            return Result(0, "2.6.13", "") if a[-1] == "phd2" else Result(1, "", "not installed")
        if a[0] == "journalctl":
            return Result(0, "line one\nline two\n", "")
        if a[0] == "systemctl" and a[1] == "show":
            load, active = self.units.get(a[-1], ("not-found", "inactive"))
            return Result(
                0,
                f"LoadState={load}\nActiveState={active}\nSubState=x\nStateChangeTimestamp=@1765500000\n",
                "",
            )
        if a[0] == "systemctl":
            return Result(0, "", "")
        if a[0] == "wlopm":
            return Result(0, "", "")
        if a[0] == "iw":
            return Result(0, STATION_DUMP, "")
        if a[0] == "ip":
            return Result(
                0,
                '[{"dst":"10.42.0.23","lladdr":"3C:22:FB:12:34:56","state":["REACHABLE"]},'
                '{"dst":"10.42.0.99","lladdr":"de:ad:be:ef:00:01","state":["STALE"]}]',
                "",
            )
        assert a[0] == "nmcli", a
        if a[1:] == ["-t", "-f", "NAME,UUID,TYPE,DEVICE,ACTIVE", "connection", "show"]:
            return Result(0, "\n".join(self.conn_line(c) for c in self.conns) + "\n", "")
        if a[1:4] == ["-t", "-f", "DEVICE,STATE"]:
            wifi_up = any(c[3] == "wlan0" and c[4] == "yes" for c in self.conns)
            return Result(0, f"wlan0:{'connected' if wifi_up else 'disconnected'}\neth0:unavailable\n", "")
        if "IP4.ADDRESS,IP4.GATEWAY" in a:
            return Result(0, "IP4.ADDRESS[1]:192.168.1.104/24\nIP4.GATEWAY:192.168.1.1\n", "")
        if a[1:4] == ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"]:
            return Result(
                0,
                "*:Home\\:Net:80:WPA2\n:Home\\:Net:40:WPA2\n:Cafe:55:\n:Observatory:30:WPA2\n::20:WPA2\n",
                "",
            )
        if "connection" in a and "show" in a and a[-1] in self.ssids | {HOT_UUID: ""}:
            uuid = a[-1]
            fields = {
                "802-11-wireless.ssid": self.ssids.get(uuid, ""),
                "802-11-wireless.mode": "ap" if uuid == HOT_UUID else "infrastructure",
                **self.ipv4.get(uuid, {}),
            }
            return Result(0, "\n".join(f"{k}:{v}" for k, v in fields.items()) + "\n", "")
        if a[1:4] == ["device", "wifi", "connect"]:
            if self.connect_error:
                self.conns.append([a[4], "33333333-new", "802-11-wireless", "", "no"])
                self.ssids["33333333-new"] = a[4]
                return Result(4, "", self.connect_error)
            return Result(0, "Device 'wlan0' successfully activated", "")
        if a[1:4] == ["device", "wifi", "hotspot"]:
            self.conns = [c[:3] + ["", "no"] for c in self.conns]
            self.conns.append(["indica-hotspot", HOT_UUID, "802-11-wireless", "wlan0", "yes"])
            return Result(0, "", "")
        if a[1:] == ["-t", "-f", "UUID,TIMESTAMP", "connection", "show"]:
            return Result(0, f"{HOME_UUID}:1797074681\n{HOT_UUID}:1797074651\n", "")
        if a[1:3] == ["connection", "down"]:
            self.conns = [c[:3] + ["", "no"] if c[1] == a[3] else c for c in self.conns]
            return Result(0, "", "")
        if a[1:3] == ["connection", "up"]:
            self.conns = [c[:3] + ["wlan0", "yes"] if c[1] == a[3] else c for c in self.conns]
            return Result(0, "", "")
        if a[1:3] == ["connection", "delete"]:
            self.conns = [c for c in self.conns if c[1] != a[3]]
            return Result(0, "", "")
        return Result(0, "", "")


@pytest.fixture(autouse=True)
def no_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never send real DNS queries to the hotspot address."""
    monkeypatch.setattr(stations, "_ptr_query", lambda ip, server: None)


@pytest.fixture(autouse=True)
def wayland(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A runtime dir with a compositor socket, so screen on/off uses wlopm."""
    runtime = tmp_path / "run"
    runtime.mkdir()
    (runtime / "wayland-0").touch()
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    return runtime


@pytest.fixture
def root(tmp_path: Path) -> Path:
    files = {
        "proc/meminfo": "MemTotal:        8000000 kB\nMemFree: 1 kB\nMemAvailable:    6000000 kB\n",
        "proc/loadavg": "0.42 0.30 0.20 1/200 1234\n",
        "proc/uptime": "3725.50 100.00\n",
        "sys/class/thermal/thermal_zone0/temp": "59400\n",
        "etc/os-release": 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\n',
        "etc/machine-id": "0123456789abcdef0123456789abcd3f\n",
        "proc/device-tree/model": "Raspberry Pi 4 Model B Rev 1.4\x00",
        "sys/class/backlight/10-0045/max_brightness": "255\n",
        "sys/class/backlight/10-0045/brightness": "255\n",
    }
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return tmp_path


@pytest.fixture
def pi() -> FakePi:
    return FakePi()


@pytest.fixture
def backend(root: Path, pi: FakePi, tmp_path: Path) -> LinuxBackend:
    return LinuxBackend(EventBus(), StateStore(tmp_path / "state.json"), runner=pi, root=root)


def test_split_terse_unescapes() -> None:
    assert split_terse("*:Home\\:Net:80:WPA2") == ["*", "Home:Net", "80", "WPA2"]
    assert split_terse("a\\\\b:c") == ["a\\b", "c"]


def test_vitals_and_about_from_proc(root: Path) -> None:
    info = SysInfo(root)
    v = info.vitals()
    assert (v.cpu_temp_c, v.load1, v.mem_total_mb, v.mem_used_mb, v.uptime_s) == (
        59.4,
        0.42,
        7812,
        1953,
        3725,
    )
    assert info.os_name() == "Debian GNU/Linux 13 (trixie)"
    assert info.board() == "Raspberry Pi 4 Model B Rev 1.4"


def test_backlight_percent(root: Path) -> None:
    bl = Backlight.find(root)
    assert bl is not None and bl.max == 255
    bl.set_percent(60)
    assert bl.raw() == 153
    bl.set_percent(0)
    assert bl.raw() == 0
    bl.set_percent(1)
    assert bl.raw() == 3


def test_unit_states() -> None:
    assert unit_state(parse_show("LoadState=not-found\nActiveState=inactive")) is None
    assert unit_state(parse_show("LoadState=loaded\nActiveState=active")) == ServiceState.RUNNING
    assert unit_state(parse_show("LoadState=loaded\nActiveState=activating")) == ServiceState.STARTING
    assert unit_state(parse_show("LoadState=loaded\nActiveState=failed")) == ServiceState.FAILED


def test_service_monitor(pi: FakePi) -> None:
    monitor = ServiceMonitor(pi)
    phd2 = asyncio.run(monitor.check(ServiceId.PHD2, "2.6.13"))
    assert phd2.state == ServiceState.STOPPED and not phd2.installed
    indi = asyncio.run(monitor.check(ServiceId.INDI, "—"))
    assert indi.state == ServiceState.FAILED and indi.log_tail == ["line one", "line two"]
    pi.units["indica-phd2.service"] = ("loaded", "active")
    # Running, but nothing answers on port 4400 in the test: degraded.
    assert asyncio.run(monitor.check(ServiceId.PHD2, "2.6.13")).state == ServiceState.DEGRADED


def test_network_state_and_access(backend: LinuxBackend) -> None:
    state = asyncio.run(backend._refresh_network())
    [conn] = state.connections
    assert (conn.id, conn.kind, conn.name, conn.address, conn.gateway, conn.signal) == (
        HOME_UUID,
        "wifi",
        "Home:Net",
        "192.168.1.104",
        "192.168.1.1",
        80,
    )
    by_ssid = {n.ssid: n for n in state.networks}
    assert list(by_ssid) == ["Home:Net", "Cafe", "Observatory"]  # deduplicated, empty SSID dropped
    assert by_ssid["Home:Net"].connected and by_ssid["Home:Net"].saved
    assert not by_ssid["Cafe"].secure
    assert state.hotspot.ssid == "Indica-CD3F"  # from /etc/machine-id
    access = asyncio.run(backend._access_info())
    assert access.mode == "wifi" and access.urls[0] == "http://192.168.1.104"


def test_connect_wrong_password_removes_new_profile(backend: LinuxBackend, pi: FakePi) -> None:
    pi.connect_error = "Error: Connection activation failed: Secrets were required, but not provided."
    with pytest.raises(ApiError) as err:
        asyncio.run(backend.connect(ConnectRequest(ssid="Observatory", password="wrongpass1")))
    assert err.value.code == "network.auth_failed"
    assert ("nmcli", "connection", "delete", "33333333-new") in pi.calls


def test_connect_requires_password_for_new_secure_network(backend: LinuxBackend) -> None:
    with pytest.raises(ApiError) as err:
        asyncio.run(backend.connect(ConnectRequest(ssid="Observatory")))
    assert err.value.code == "network.password_required"


def test_static_ip_commands(backend: LinuxBackend, pi: FakePi) -> None:
    asyncio.run(backend._refresh_network())
    asyncio.run(
        backend.set_ipv4(
            HOME_UUID,
            Ipv4Config(
                method="manual", address="192.168.1.50", prefix=24, gateway="192.168.1.1", dns=["1.1.1.1"]
            ),
        )
    )
    assert (
        "nmcli",
        "connection",
        "modify",
        HOME_UUID,
        "ipv4.method",
        "manual",
        "ipv4.addresses",
        "192.168.1.50/24",
        "ipv4.gateway",
        "192.168.1.1",
        "ipv4.dns",
        "1.1.1.1",
    ) in pi.calls
    assert ("nmcli", "connection", "up", HOME_UUID) in pi.calls


def test_hotspot_is_created_and_reported(backend: LinuxBackend, pi: FakePi) -> None:
    asyncio.run(backend.update_hotspot(HotspotUpdate(enabled=True)))
    created = [c for c in pi.calls if c[1:4] == ("device", "wifi", "hotspot")]
    assert created and "Indica-CD3F" in created[0]
    state = asyncio.run(backend._refresh_network())
    assert state.hotspot.enabled and state.connections == []
    access = asyncio.run(backend._access_info())
    assert access.mode == "hotspot" and access.urls == ["http://10.42.0.1"]


def test_backlight_follows_theme_and_screen(backend: LinuxBackend, root: Path, pi: FakePi) -> None:
    raw = root / "sys/class/backlight/10-0045/brightness"
    asyncio.run(backend.update_display(DisplayUpdate(brightness=100)))
    assert raw.read_text() == "255"
    asyncio.run(backend.update_display(DisplayUpdate(theme="red", brightness=10)))
    assert raw.read_text() == "26"
    asyncio.run(backend.set_screen(False))
    assert raw.read_text() == "0"
    assert ("wlopm", "--off", "DSI-1") in pi.calls
    asyncio.run(backend.set_screen(True))
    assert raw.read_text() == "26"
    assert ("wlopm", "--on", "DSI-1") in pi.calls
    assert asyncio.run(backend.display()).hardware_backlight


def test_restart_needs_installed_unit(backend: LinuxBackend, pi: FakePi) -> None:
    with pytest.raises(ApiError) as err:
        asyncio.run(backend.restart_service(ServiceId.PHD2))
    assert err.value.code == "service.not_installed"
    asyncio.run(backend.restart_service(ServiceId.INDI))
    assert ("systemctl", "--no-ask-password", "restart", "indica-indi.service") in pi.calls


def test_hotspot_off_rejoins_saved_network_not_hotspot(backend: LinuxBackend, pi: FakePi) -> None:
    asyncio.run(backend.update_hotspot(HotspotUpdate(enabled=True)))
    asyncio.run(backend.update_hotspot(HotspotUpdate(enabled=False)))
    assert ("nmcli", "connection", "up", HOME_UUID) in pi.calls
    assert not any(c[1:3] == ("device", "connect") for c in pi.calls)
    state = asyncio.run(backend._refresh_network())
    assert not state.hotspot.enabled and [c.name for c in state.connections] == ["Home:Net"]


def test_station_dump_and_neighbors() -> None:
    assert stations.parse_station_dump(STATION_DUMP) == {
        "3c:22:fb:12:34:56": {"signal": -48, "connected": 312},
        "a4:83:e7:9a:bc:de": {"signal": -71, "connected": 45},
    }
    neighbors = stations.parse_neighbors(
        '[{"dst":"10.42.0.23","lladdr":"3C:22:FB:12:34:56","state":["STALE"]}]'
    )
    assert neighbors == {"3c:22:fb:12:34:56": ("10.42.0.23", ["STALE"])}


def test_hotspot_lists_connected_devices(
    backend: LinuxBackend, pi: FakePi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(stations, "_ptr_query", lambda ip, server: "Pixel-8" if ip == "10.42.0.23" else None)
    asyncio.run(backend.update_hotspot(HotspotUpdate(enabled=True)))
    clients = asyncio.run(backend._refresh_network()).hotspot.clients
    assert [(c.name, c.ip, c.signal_dbm, c.connected_s) for c in clients] == [
        ("Pixel-8", "10.42.0.23", -48, 312),
        (None, None, -71, 45),
    ]


def test_ptr_query_against_a_local_dns_server() -> None:
    """dnsmasq answers reverse lookups for DHCP clients; check the packet handling end to end."""
    import socket
    import struct
    import threading

    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.settimeout(3)
    server.bind(("127.0.0.1", 0))
    port = server.getsockname()[1]

    def answer() -> None:
        query, addr = server.recvfrom(512)
        qid = query[:2]
        question = query[12:]
        name = b"\x07Pixel-8\x03lan\x00"
        rr = b"\xc0\x0c" + struct.pack(">HHIH", 12, 1, 60, len(name)) + name  # pointer to the question name
        server.sendto(qid + struct.pack(">HHHHH", 0x8180, 1, 1, 0, 0) + question + rr, addr)

    thread = threading.Thread(target=answer, daemon=True)
    thread.start()
    try:
        assert REAL_PTR_QUERY("10.42.0.23", "127.0.0.1", port=port) == "Pixel-8"
    finally:
        thread.join(2)
        server.close()


def test_wayland_socket_is_found_when_it_appears_later(
    wayland: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At boot the console API starts before labwc; the socket must be found once it exists."""
    (wayland / "wayland-0").unlink()
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert not _find_wayland_display()
    (wayland / "wayland-1").touch()
    (wayland / "wayland-1.lock").touch()
    assert _find_wayland_display()
    import os

    assert os.environ["WAYLAND_DISPLAY"] == "wayland-1"


def test_wayland_runtime_dir_defaults_to_the_users(wayland: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """As a system service there is no XDG_RUNTIME_DIR; the kiosk's is /run/user/<uid>, and it is
    exported for wlopm."""
    import os

    monkeypatch.delenv("XDG_RUNTIME_DIR")
    real_path = Path
    seen: list[str] = []

    def fake_path(p: str) -> Path:
        seen.append(str(p))
        return wayland if str(p) == f"/run/user/{os.getuid()}" else real_path(p)

    monkeypatch.setattr("indica.console.linux.backend.Path", fake_path)
    assert _find_wayland_display()
    assert seen[0] == f"/run/user/{os.getuid()}"
    assert os.environ["XDG_RUNTIME_DIR"] == f"/run/user/{os.getuid()}"
    assert os.environ["WAYLAND_DISPLAY"] == "wayland-0"


def _fake_input(root: Path, name: str, ev: str) -> Path:
    """An input device: its sysfs capabilities and a FIFO standing in for /dev/input/<name>."""
    caps = root / "sys/class/input" / name / "device/capabilities/ev"
    caps.parent.mkdir(parents=True, exist_ok=True)
    caps.write_text(ev + "\n")
    dev = root / "dev/input" / name
    dev.parent.mkdir(parents=True, exist_ok=True)
    os.mkfifo(dev)
    return dev


def test_input_devices_skip_switch_only(root: Path) -> None:
    _fake_input(root, "event0", "b")  # touchscreen: EV_SYN, EV_KEY, EV_ABS
    _fake_input(root, "event2", "21")  # HDMI jack: EV_SYN, EV_SW
    assert [p.name for p in input_devices(root)] == ["event0"]


def test_touch_while_screen_off_wakes_it(backend: LinuxBackend, root: Path, pi: FakePi) -> None:
    """Chromium gets no input while the output is off, so the API wakes the screen on a touch."""
    touch = _fake_input(root, "event0", "b")
    raw = root / "sys/class/backlight/10-0045/brightness"
    events: list = []

    async def scenario() -> None:
        async with backend.events.subscribe() as queue:
            backend._wake.grace = 0.2
            await backend.set_screen(False)
            assert backend._wake.watching and raw.read_text() == "0"
            writer = os.open(touch, os.O_WRONLY | os.O_NONBLOCK)
            try:
                os.write(writer, b"\0" * 24)  # the finger lifting off the screen-off button
                await asyncio.sleep(0.1)
                assert backend._wake.watching and queue.empty()
                await asyncio.sleep(0.15)
                os.write(writer, b"\0" * 24)  # a tap to wake
                events.append(await asyncio.wait_for(queue.get(), 2))
            finally:
                os.close(writer)
            await asyncio.sleep(0)

    asyncio.run(scenario())
    assert (events[0].type, events[0].data) == ("screen", {"on": True})
    assert pi.calls[-1] == ("wlopm", "--on", "DSI-1")
    assert raw.read_text() != "0"
    assert not backend._wake.watching


def test_screen_on_stops_watching(backend: LinuxBackend, root: Path) -> None:
    _fake_input(root, "event0", "b")

    async def scenario() -> None:
        await backend.set_screen(False)
        assert backend._wake.watching
        await backend.set_screen(True)
        assert not backend._wake.watching

    asyncio.run(scenario())
