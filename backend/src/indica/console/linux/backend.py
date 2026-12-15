"""Console backend for Raspberry Pi OS.

Real: display (sysfs backlight), service status (systemd + probes), vitals, About, power,
network (NetworkManager). Still simulated (inherited): updates and factory reset, which need the
Indica apt repository and release manifests.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from ... import __version__
from ..errors import ApiError
from ..events import EventBus
from ..models import (
    About,
    AccessInfo,
    Connection,
    ConnectRequest,
    DisplayState,
    DisplayUpdate,
    Hotspot,
    HotspotUpdate,
    Ipv4Config,
    Ipv4Method,
    NetworkState,
    Phd2AppState,
    ServiceId,
    ServiceState,
    Status,
    Theme,
    WifiNetwork,
)
from ..simulated import SimulatedBackend, _random_password
from ..store import StateStore
from ..validation import validate_ipv4
from .nm import ETHERNET_TYPE, HOTSPOT, WIFI_TYPE, NetworkManager
from .run import Runner, run
from .services import UNITS, ServiceMonitor
from .stations import hotspot_clients
from .sysinfo import Backlight, SysInfo
from .wake import InputWatcher

log = logging.getLogger(__name__)

STATUS_INTERVAL = 3.0
NETWORK_INTERVAL = 10.0
AUTO_HOTSPOT_AFTER = 45.0
HOTSPOT_ADDRESS = "10.42.0.1"


class LinuxBackend(SimulatedBackend):
    def __init__(
        self,
        events: EventBus,
        store: StateStore,
        *,
        runner: Runner = run,
        root: Path = Path("/"),
        backlight: Backlight | None = None,
        wifi_device: str = "wlan0",
        ethernet_device: str = "eth0",
        output: str | None = None,
    ) -> None:
        self.sys = SysInfo(root)
        if "password" not in store.get("hotspot"):
            # A per-device hotspot name, so two Indica boxes at a star party don't collide.
            suffix = (self.sys._read("/etc/machine-id") or _random_password(4))[-4:].upper()
            store.put("hotspot", {"ssid": f"Indica-{suffix}", "password": _random_password(), "auto": True})
        super().__init__(events, store)
        self.runner = runner
        self.backlight = backlight if backlight is not None else Backlight.find(root)
        self.nm = NetworkManager(runner, wifi_device)
        self.monitor = ServiceMonitor(runner)
        self.ethernet_device = ethernet_device
        self.output = output or os.environ.get("INDICA_OUTPUT", "DSI-1")
        self._status: Status | None = None
        self._network: NetworkState | None = None
        self._versions: dict[ServiceId, str] = {}
        self._screen_on = True
        self._wake = InputWatcher(self._input_while_off, root)
        self._loops: list[asyncio.Task] = []

    # --- lifecycle ------------------------------------------------------------------------

    async def start(self) -> None:
        for service in ServiceId:
            self._versions[service] = await self.monitor.version(service) or (
                __version__ if service == ServiceId.WEB else "—"
            )
        await self.set_screen(True)
        self._loops = [
            asyncio.create_task(self._poll(self._refresh_status, STATUS_INTERVAL)),
            asyncio.create_task(self._poll(self._refresh_network, NETWORK_INTERVAL)),
            asyncio.create_task(self._auto_hotspot()),
        ]

    async def stop(self) -> None:
        for task in self._loops:
            task.cancel()
        self._wake.stop()
        await super().stop()

    async def _poll(self, refresh, interval: float) -> None:
        while True:
            try:
                await refresh()
            except Exception:  # keep polling; one bad read must not stop the console
                log.exception("refresh failed")
            await asyncio.sleep(interval)

    # --- status ---------------------------------------------------------------------------

    async def _refresh_status(self) -> Status:
        services = await asyncio.gather(
            *(self.monitor.check(s, self._versions.get(s, "—")) for s in ServiceId)
        )
        self._status = Status(
            services=list(services), vitals=self.sys.vitals(), access=await self._access_info()
        )
        self.events.publish("status", self._status)
        return self._status

    async def status(self) -> Status:
        return self._status or await self._refresh_status()

    async def restart_service(self, service: ServiceId) -> None:
        if not await self.monitor.installed(service):
            raise ApiError("service.not_installed", 404, service=service.value)
        result = await self.runner("systemctl", "--no-ask-password", "restart", UNITS[service])
        if not result.ok:
            raise ApiError("service.restart_failed", 502, detail=result.err.strip()[:200])
        await self._refresh_status()

    def _phd2_busy(self) -> Phd2AppState | None:
        phd2 = next((s for s in (self._status.services if self._status else []) if s.id == "phd2"), None)
        if (
            phd2
            and phd2.state == ServiceState.RUNNING
            and phd2.detail.phd2_state in (Phd2AppState.GUIDING, Phd2AppState.CALIBRATING)
        ):
            return phd2.detail.phd2_state
        return None

    # --- network --------------------------------------------------------------------------

    async def _access_info(self) -> AccessInfo:
        hostname = self.sys.hostname()
        hotspot = self.store.get("hotspot")
        states = await self.nm.device_states()
        conns = await self.nm.connections()
        if any(c.name == HOTSPOT and c.active for c in conns):
            return AccessInfo(
                hostname=hostname,
                mode="hotspot",
                urls=[f"http://{HOTSPOT_ADDRESS}"],
                hotspot_ssid=hotspot.get("ssid"),
                hotspot_password=hotspot.get("password"),
            )
        for device, mode in ((self.nm.wifi_device, "wifi"), (self.ethernet_device, "ethernet")):
            if states.get(device) == "connected":
                ip = await self.nm.device_ip(device)
                if ip.address:
                    return AccessInfo(
                        hostname=hostname,
                        mode=mode,
                        urls=[f"http://{ip.address}", f"http://{hostname}.local"],
                    )
        return AccessInfo(hostname=hostname, mode="offline", urls=[])

    def _online(self) -> bool:
        return bool(self._status and self._status.access.mode in ("wifi", "ethernet"))

    async def _refresh_network(self) -> NetworkState:
        conns = await self.nm.connections()
        scan = await self.nm.scan_results()
        saved = await self.nm.saved_wifi()
        hotspot_active = any(c.name == HOTSPOT and c.active for c in conns)
        connections: list[Connection] = []
        for conn in conns:
            if not conn.active or conn.name == HOTSPOT or conn.type not in (WIFI_TYPE, ETHERNET_TYPE):
                continue
            d = await self.nm.details(
                conn.uuid, "802-11-wireless.ssid", "ipv4.method", "ipv4.addresses", "ipv4.gateway", "ipv4.dns"
            )
            ip = await self.nm.device_ip(conn.device)
            manual = d.get("ipv4.method") == "manual"
            address, _, prefix = d.get("ipv4.addresses", "").partition("/")
            wifi = conn.type == WIFI_TYPE
            ssid = d.get("802-11-wireless.ssid") or conn.name
            connections.append(
                Connection(
                    id=conn.uuid,
                    kind="wifi" if wifi else "ethernet",
                    name=ssid if wifi else "Ethernet",
                    connected=True,
                    signal=next((s.signal for s in scan if s.in_use), None) if wifi else None,
                    address=ip.address,
                    prefix=ip.prefix,
                    gateway=ip.gateway,
                    ipv4=Ipv4Config(
                        method=Ipv4Method.MANUAL if manual else Ipv4Method.AUTO,
                        address=address if manual else None,
                        prefix=int(prefix) if manual and prefix.isdigit() else None,
                        gateway=(d.get("ipv4.gateway") or None) if manual else None,
                        dns=[x for x in d.get("ipv4.dns", "").split(",") if x] if manual else [],
                    ),
                )
            )
        networks = [
            WifiNetwork(
                ssid=s.ssid,
                signal=s.signal,
                secure=s.secure,
                saved=s.ssid in saved,
                connected=s.in_use and not hotspot_active,
            )
            for s in scan
        ]
        h = self.store.get("hotspot")
        clients = []
        if hotspot_active:
            clients = await hotspot_clients(self.runner, self.nm.wifi_device, HOTSPOT_ADDRESS)
        self._network = NetworkState(
            connections=connections,
            networks=networks,
            scanning=self._scanning,
            hotspot=Hotspot(
                enabled=hotspot_active,
                auto=h.get("auto", True),
                ssid=h["ssid"],
                password=h["password"],
                address=HOTSPOT_ADDRESS,
                clients=clients,
            ),
        )
        self.events.publish("network", self._network)
        return self._network

    async def _changed(self) -> None:
        await self._refresh_network()
        await self._refresh_status()

    async def network(self) -> NetworkState:
        return self._network or await self._refresh_network()

    async def scan(self) -> None:
        if self._scanning:
            return
        self._scanning = True
        await self._refresh_network()
        self._spawn(self._finish_scan())

    async def _finish_scan(self) -> None:
        try:
            await self.nm.rescan()
            # Results arrive asynchronously over a few seconds; show them as they come in.
            await asyncio.sleep(3)
            await self._refresh_network()
            await asyncio.sleep(4)
        finally:
            self._scanning = False
            await self._refresh_network()

    async def connect(self, request: ConnectRequest) -> None:
        network = await self.network()
        target = next((n for n in network.networks if n.ssid == request.ssid), None)
        if target is None:
            raise ApiError("network.not_found", 404, ssid=request.ssid)
        if target.secure and not target.saved and not request.password:
            raise ApiError("network.password_required", ssid=request.ssid)
        if request.password is not None and target.secure and len(request.password) < 8:
            raise ApiError("network.password_too_short", min=8)
        if network.hotspot.enabled:
            await self.nm.stop_hotspot()
        try:
            await self.nm.connect(request.ssid, request.password, request.autoconnect)
        finally:
            await self._changed()

    def _find(self, connection_id: str) -> Connection | None:
        return next(
            (c for c in (self._network.connections if self._network else []) if c.id == connection_id), None
        )

    async def disconnect(self, connection_id: str) -> None:
        await self.network()
        conn = self._find(connection_id)
        if conn is None:
            raise ApiError("network.connection_not_found", 404, id=connection_id)
        if conn.kind == "ethernet":
            raise ApiError("network.cannot_disconnect_ethernet")
        await self.nm.down(connection_id)
        await self._changed()

    async def forget(self, ssid: str) -> None:
        uuid = (await self.nm.saved_wifi()).get(ssid)
        if uuid is None:
            raise ApiError("network.not_saved", 404, ssid=ssid)
        await self.nm.delete(uuid)
        await self._changed()

    async def set_ipv4(self, connection_id: str, config: Ipv4Config) -> None:
        await self.network()
        if self._find(connection_id) is None:
            raise ApiError("network.connection_not_found", 404, id=connection_id)
        v = validate_ipv4(config)
        await self.nm.set_ipv4(connection_id, v.method.value, v.address, v.prefix, v.gateway, v.dns)
        await self._changed()

    async def update_hotspot(self, update: HotspotUpdate) -> None:
        h = self.store.get("hotspot")
        for key in ("ssid", "password", "auto"):
            value = getattr(update, key)
            if value is not None:
                h[key] = value
        self.store.put("hotspot", h)
        if update.enabled is True:
            await self.nm.start_hotspot(h["ssid"], h["password"])
        elif update.enabled is False:
            await self.nm.stop_hotspot()
        elif update.ssid is not None or update.password is not None:
            await self.nm.update_hotspot_profile(h["ssid"], h["password"])
        await self._changed()

    async def _auto_hotspot(self) -> None:
        """At boot: if no network connects within a while, start the hotspot (if enabled)."""
        await asyncio.sleep(AUTO_HOTSPOT_AFTER)
        h = self.store.get("hotspot")
        status = await self._refresh_status()
        if h.get("auto", True) and status.access.mode == "offline":
            log.info("no network after %.0f s: starting the hotspot", AUTO_HOTSPOT_AFTER)
            await self.nm.start_hotspot(h["ssid"], h["password"])
            await self._changed()

    # --- display --------------------------------------------------------------------------

    def _apply_backlight(self) -> None:
        if not self.backlight:
            return
        settings = self._display_settings()
        percent = settings.red_brightness if settings.theme == Theme.RED else settings.brightness
        try:
            self.backlight.set_percent(percent if self._screen_on else 0)
        except OSError:
            log.warning("cannot write the backlight at %s", self.backlight.path)

    async def display(self) -> DisplayState:
        hardware = bool(self.backlight and self.backlight.writable)
        return DisplayState(**self._display_settings().model_dump(), hardware_backlight=hardware)

    async def update_display(self, update: DisplayUpdate) -> DisplayState:
        state = await super().update_display(update)
        self._apply_backlight()
        return state

    async def set_screen(self, on: bool) -> None:
        """Screen off: backlight to 0 and, where the compositor supports it, power the output down
        (DPMS), which also switches off backlights that still glow at brightness 0.

        With the output off, Chromium holds taps back until it is on again, so the page cannot
        wake the screen: a touch is watched for here instead (see wake.py)."""
        self._screen_on = on
        if on:
            self._wake.stop()
            await self._output_power(True)
            self._apply_backlight()
        else:
            self._apply_backlight()
            await self._output_power(False)
            self._wake.start()

    def _input_while_off(self) -> None:
        self._spawn(self._wake_screen())

    async def _wake_screen(self) -> None:
        if self._screen_on:
            return
        log.info("input while the screen is off: waking it")
        await self.set_screen(True)
        self.events.publish("screen", {"on": True})

    async def _output_power(self, on: bool) -> None:
        if not _find_wayland_display():
            log.info("no Wayland compositor yet; screen %s uses the backlight only", "on" if on else "off")
            return
        result = await self.runner("wlopm", "--on" if on else "--off", self.output, timeout=5)
        if not result.ok and result.code != 127:  # 127: wlopm not installed
            log.warning("wlopm %s %s failed: %s", "on" if on else "off", self.output, result.err.strip())

    # --- system ---------------------------------------------------------------------------

    async def about(self) -> About:
        return About(
            indica=__version__,
            phd2=self._versions.get(ServiceId.PHD2, "—"),
            indi=self._versions.get(ServiceId.INDI, "—"),
            os=self.sys.os_name(),
            board=self.sys.board(),
            ram_mb=self.sys.meminfo().get("MemTotal", 0) // 1024,
            hostname=self.sys.hostname(),
        )

    async def power(self, action: str) -> None:
        self.events.publish("power", {"action": action, "state": "started"})
        self._spawn(self._do_power(action))

    async def _do_power(self, action: str) -> None:
        await asyncio.sleep(1)  # let the console show the power screen first
        verb = "reboot" if action == "reboot" else "poweroff"
        result = await self.runner("systemctl", "--no-ask-password", verb)
        if not result.ok:
            log.error("systemctl %s failed: %s", verb, result.err.strip())
            self.events.publish("power", {"action": action, "state": "failed"})


def _find_wayland_display() -> bool:
    """Point WAYLAND_DISPLAY at the kiosk compositor's socket; True if one exists.

    Checked at every use, not once: at boot this service starts before labwc creates its socket,
    and labwc may be restarted later. As a system service the console API has no XDG_RUNTIME_DIR;
    the kiosk runs as the same user, so its socket is in that user's runtime directory."""
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if not Path(runtime).is_dir():
        return False
    os.environ["XDG_RUNTIME_DIR"] = runtime  # wlopm needs both variables
    current = os.environ.get("WAYLAND_DISPLAY")
    if current and (Path(runtime) / current).exists():
        return True
    sockets = sorted(p.name for p in Path(runtime).glob("wayland-*") if not p.name.endswith(".lock"))
    if not sockets:
        return False
    os.environ["WAYLAND_DISPLAY"] = sockets[0]
    return True


def backlight_from_env() -> Backlight | None:
    path = os.environ.get("INDICA_BACKLIGHT")
    return Backlight(Path(path)) if path else None
