"""A simulated Pi for development: services, Wi-Fi, hotspot, backlight and updates in memory.

Behavior worth knowing when testing the UI:
- INDI starts in the *failed* state, so the Restart button is visible.
- Connecting to a Wi-Fi network fails with ``network.auth_failed`` when the password starts with "wrong".
- Updates are refused while PHD2 is guiding unless ``force`` is set.
"""

from __future__ import annotations

import asyncio
import random
import secrets
import string
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from .backend import ConsoleBackend
from .errors import ApiError
from .events import EventBus
from .models import (
    SCREEN_TIMEOUTS,
    About,
    AccessInfo,
    Connection,
    ConnectRequest,
    DisplaySettings,
    DisplayState,
    DisplayUpdate,
    Hotspot,
    HotspotClient,
    HotspotUpdate,
    InstallRequest,
    Ipv4Config,
    Ipv4Method,
    Job,
    JobState,
    JobStep,
    NetworkState,
    PasswordState,
    Phd2AppState,
    Release,
    Service,
    ServiceDetail,
    ServiceId,
    ServiceState,
    Status,
    Theme,
    UpdatesState,
    Vitals,
    WifiNetwork,
)
from .store import StateStore, hash_password
from .validation import validate_ipv4

HOSTNAME = "indica"
HOTSPOT_ADDRESS = "10.42.0.1"


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class _Wifi:
    ssid: str
    signal: int
    secure: bool
    subnet: str  # the simulated network's subnet, e.g. "192.168.1"


@dataclass
class _Profile:
    """A saved network (NetworkManager connection profile)."""

    password: str | None
    ipv4: Ipv4Config = field(default_factory=lambda: Ipv4Config(method=Ipv4Method.AUTO))
    dhcp_host: int = field(default_factory=lambda: random.randint(20, 200))


_RELEASES = [
    Release(
        version="0.2.0",
        date="2026-12-01",
        channel="stable",
        phd2="2.6.13",
        indi="2.1.2",
        notes="Console: hotspot QR codes, faster health checks. INDI 2.1.2.",
    ),
    Release(
        version="0.1.1",
        date="2026-11-10",
        channel="stable",
        phd2="2.6.13",
        indi="2.1.1",
        notes="Fixes Wi-Fi reconnect after hotspot.",
    ),
    Release(
        version="0.1.0",
        date="2026-10-20",
        channel="stable",
        phd2="2.6.13",
        indi="2.1.1",
        notes="First release.",
    ),
]


class SimulatedBackend(ConsoleBackend):
    def __init__(self, events: EventBus, store: StateStore, *, speed: float = 1.0) -> None:
        """``speed`` scales every simulated delay; tests use 0."""
        super().__init__(events)
        self.store = store
        self.speed = speed
        self._tasks: set[asyncio.Task] = set()
        self._ticker: asyncio.Task | None = None
        self._started = _now() - timedelta(hours=3, minutes=12)

        now = _now()
        self._services: dict[ServiceId, Service] = {
            ServiceId.PHD2: Service(
                id=ServiceId.PHD2,
                state=ServiceState.RUNNING,
                since=now - timedelta(hours=3),
                version="2.6.13",
                detail=ServiceDetail(phd2_state=Phd2AppState.GUIDING, rms_arcsec=0.62),
                log_tail=["Guiding started", "Dither settled in 8.2 s"],
            ),
            ServiceId.INDI: Service(
                id=ServiceId.INDI,
                state=ServiceState.FAILED,
                since=now - timedelta(minutes=2),
                version="2.1.1",
                detail=ServiceDetail(drivers_running=4, drivers_total=5, failing_driver="indi_asi_ccd"),
                log_tail=[
                    "indi_asi_ccd: Terminated by signal 11",
                    "indiserver: restart limit reached for indi_asi_ccd",
                ],
            ),
            ServiceId.WEB: Service(
                id=ServiceId.WEB,
                state=ServiceState.RUNNING,
                since=now - timedelta(hours=3),
                version="0.1.0",
                detail=ServiceDetail(clients=2),
                log_tail=["GET /api/status 200"],
            ),
        }
        self._vitals = Vitals(
            cpu_temp_c=46.0,
            load1=0.8,
            mem_used_mb=1900,
            mem_total_mb=4096,
            disk_used_gb=12.4,
            disk_total_gb=58.0,
            uptime_s=0,
        )

        self._wifi = [
            _Wifi("HomeWiFi", 78, True, "192.168.1"),
            _Wifi("Observatory", 55, True, "10.0.0"),
            _Wifi("StarParty-Guest", 41, False, "172.16.5"),
            _Wifi("Neighbour-5G", 22, True, "192.168.50"),
        ]
        self._profiles: dict[str, _Profile] = {"HomeWiFi": _Profile("correct-horse", dhcp_host=42)}
        self._current: str | None = "HomeWiFi"
        self._ethernet = False
        self._scanning = False

        saved_hotspot = store.get("hotspot")
        self._hotspot = Hotspot(
            enabled=False,
            auto=saved_hotspot.get("auto", True),
            ssid=saved_hotspot.get("ssid", "Indica-3F2A"),
            password=saved_hotspot.get("password", _random_password()),
            address=HOTSPOT_ADDRESS,
        )
        if not saved_hotspot:
            self._save_hotspot()

        self._installed = "0.1.0"
        self._system_packages = 14
        self._last_checked: datetime | None = None
        self._jobs: dict[str, Job] = {}

    # --- lifecycle ------------------------------------------------------------------------

    async def start(self) -> None:
        if self.speed > 0:
            self._ticker = asyncio.create_task(self._tick())

    async def stop(self) -> None:
        if self._ticker:
            self._ticker.cancel()
        for task in list(self._tasks):
            task.cancel()

    async def _tick(self) -> None:
        while True:
            await asyncio.sleep(2)
            v = self._vitals
            v.cpu_temp_c = round(min(70, max(38, v.cpu_temp_c + random.uniform(-0.6, 0.6))), 1)
            v.load1 = round(min(4, max(0.1, v.load1 + random.uniform(-0.15, 0.15))), 2)
            v.mem_used_mb = int(min(3600, max(1500, v.mem_used_mb + random.randint(-30, 30))))
            phd2 = self._services[ServiceId.PHD2]
            if phd2.state == ServiceState.RUNNING and phd2.detail.phd2_state == Phd2AppState.GUIDING:
                phd2.detail.rms_arcsec = round(
                    min(1.4, max(0.35, (phd2.detail.rms_arcsec or 0.6) + random.uniform(-0.05, 0.05))), 2
                )
            self.events.publish("status", await self.status())

    async def _sleep(self, seconds: float) -> None:
        if self.speed > 0:
            await asyncio.sleep(seconds * self.speed)

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    # --- status ---------------------------------------------------------------------------

    async def status(self) -> Status:
        self._vitals.uptime_s = int((_now() - self._started).total_seconds())
        return Status(
            services=[s.model_copy(deep=True) for s in self._services.values()],
            vitals=self._vitals.model_copy(),
            access=self._access(),
        )

    def _access(self) -> AccessInfo:
        if self._hotspot.enabled:
            return AccessInfo(
                hostname=HOSTNAME,
                mode="hotspot",
                urls=[f"http://{HOTSPOT_ADDRESS}"],
                hotspot_ssid=self._hotspot.ssid,
                hotspot_password=self._hotspot.password,
            )
        address = self._wifi_address()
        if address:
            return AccessInfo(
                hostname=HOSTNAME, mode="wifi", urls=[f"http://{address}", f"http://{HOSTNAME}.local"]
            )
        if self._ethernet:
            return AccessInfo(
                hostname=HOSTNAME, mode="ethernet", urls=["http://192.168.1.43", f"http://{HOSTNAME}.local"]
            )
        return AccessInfo(hostname=HOSTNAME, mode="offline", urls=[])

    async def restart_service(self, service: ServiceId) -> None:
        svc = self._services[service]
        if svc.state == ServiceState.STARTING:
            return
        svc.state = ServiceState.STARTING
        svc.since = _now()
        self.events.publish("status", await self.status())
        self._spawn(self._finish_restart(service))

    async def _finish_restart(self, service: ServiceId) -> None:
        await self._sleep(2.5)
        svc = self._services[service]
        svc.state = ServiceState.RUNNING
        svc.since = _now()
        if service == ServiceId.INDI:
            svc.detail = ServiceDetail(drivers_running=5, drivers_total=5)
            svc.log_tail = ["indiserver: startup", "indi_asi_ccd: connected"]
        elif service == ServiceId.PHD2:
            svc.detail = ServiceDetail(phd2_state=Phd2AppState.STOPPED)
            svc.log_tail = ["PHD2 started"]
        else:
            svc.detail = ServiceDetail(clients=0)
        self.events.publish("status", await self.status())

    def _phd2_busy(self) -> Phd2AppState | None:
        phd2 = self._services[ServiceId.PHD2]
        if phd2.state == ServiceState.RUNNING and phd2.detail.phd2_state in (
            Phd2AppState.GUIDING,
            Phd2AppState.CALIBRATING,
        ):
            return phd2.detail.phd2_state
        return None

    # --- network --------------------------------------------------------------------------

    def _find(self, ssid: str) -> _Wifi | None:
        return next((w for w in self._wifi if w.ssid == ssid), None)

    def _wifi_address(self) -> str | None:
        if self._hotspot.enabled or not self._current:
            return None
        profile = self._profiles[self._current]
        if profile.ipv4.method == Ipv4Method.MANUAL and profile.ipv4.address:
            return profile.ipv4.address
        net = self._find(self._current)
        return f"{net.subnet if net else '192.168.0'}.{profile.dhcp_host}"

    async def network(self) -> NetworkState:
        connections: list[Connection] = []
        if self._current and not self._hotspot.enabled:
            net = self._find(self._current)
            profile = self._profiles[self._current]
            manual = profile.ipv4.method == Ipv4Method.MANUAL
            subnet = net.subnet if net else "192.168.0"
            connections.append(
                Connection(
                    id=f"wifi:{self._current}",
                    kind="wifi",
                    name=self._current,
                    connected=True,
                    signal=net.signal if net else None,
                    address=self._wifi_address(),
                    prefix=profile.ipv4.prefix if manual else 24,
                    gateway=profile.ipv4.gateway if manual else f"{subnet}.1",
                    ipv4=profile.ipv4,
                )
            )
        if self._ethernet:
            connections.append(
                Connection(
                    id="ethernet",
                    kind="ethernet",
                    name="Ethernet",
                    connected=True,
                    address="192.168.1.43",
                    prefix=24,
                    gateway="192.168.1.1",
                    ipv4=Ipv4Config(method=Ipv4Method.AUTO),
                )
            )
        networks = [
            WifiNetwork(
                ssid=w.ssid,
                signal=w.signal,
                secure=w.secure,
                saved=w.ssid in self._profiles,
                connected=(w.ssid == self._current and not self._hotspot.enabled),
            )
            for w in sorted(self._wifi, key=lambda w: -w.signal)
        ]
        hotspot = self._hotspot.model_copy()
        if hotspot.enabled:
            hotspot.clients = [
                HotspotClient(
                    mac="3c:22:fb:12:34:56", ip="10.42.0.23", name="Pixel-8", signal_dbm=-48, connected_s=312
                ),
                HotspotClient(mac="a4:83:e7:9a:bc:de", ip="10.42.0.57", signal_dbm=-71, connected_s=45),
            ]
        return NetworkState(
            connections=connections, networks=networks, scanning=self._scanning, hotspot=hotspot
        )

    async def _publish_network(self) -> None:
        self.events.publish("network", await self.network())
        self.events.publish("status", await self.status())

    async def scan(self) -> None:
        if self._scanning:
            return
        self._scanning = True
        await self._publish_network()
        self._spawn(self._finish_scan())

    async def _finish_scan(self) -> None:
        await self._sleep(2)
        for w in self._wifi:
            w.signal = max(5, min(100, w.signal + random.randint(-6, 6)))
        self._scanning = False
        await self._publish_network()

    async def connect(self, request: ConnectRequest) -> None:
        net = self._find(request.ssid)
        if net is None:
            raise ApiError("network.not_found", 404, ssid=request.ssid)
        saved = self._profiles.get(request.ssid)
        password = request.password if request.password is not None else (saved.password if saved else None)
        if net.secure:
            if not password:
                raise ApiError("network.password_required", ssid=request.ssid)
            if len(password) < 8:
                raise ApiError("network.password_too_short", min=8)
        await self._sleep(2)
        if net.secure and password and password.startswith("wrong"):
            raise ApiError("network.auth_failed", 401, ssid=request.ssid)
        if self._hotspot.enabled:
            self._hotspot.enabled = False
        if saved:
            saved.password = password
        else:
            self._profiles[request.ssid] = _Profile(password)
        self._current = request.ssid
        await self._publish_network()

    async def disconnect(self, connection_id: str) -> None:
        if connection_id == f"wifi:{self._current}":
            self._current = None
        elif connection_id == "ethernet":
            raise ApiError("network.cannot_disconnect_ethernet")
        else:
            raise ApiError("network.connection_not_found", 404, id=connection_id)
        await self._publish_network()

    async def forget(self, ssid: str) -> None:
        if ssid not in self._profiles:
            raise ApiError("network.not_saved", 404, ssid=ssid)
        del self._profiles[ssid]
        if self._current == ssid:
            self._current = None
        await self._publish_network()

    async def set_ipv4(self, connection_id: str, config: Ipv4Config) -> None:
        if not connection_id.startswith("wifi:") or connection_id[5:] not in self._profiles:
            raise ApiError("network.connection_not_found", 404, id=connection_id)
        validated = validate_ipv4(config)
        self._profiles[connection_id[5:]].ipv4 = validated
        await self._sleep(1.5)
        await self._publish_network()

    async def update_hotspot(self, update: HotspotUpdate) -> None:
        if update.ssid is not None:
            self._hotspot.ssid = update.ssid
        if update.password is not None:
            self._hotspot.password = update.password
        if update.auto is not None:
            self._hotspot.auto = update.auto
        if update.enabled is not None and update.enabled != self._hotspot.enabled:
            await self._sleep(2)
            self._hotspot.enabled = update.enabled
            if not update.enabled and self._current is None:
                # Reconnect to the strongest saved network, as NetworkManager would.
                saved = [w for w in self._wifi if w.ssid in self._profiles]
                if saved:
                    self._current = max(saved, key=lambda w: w.signal).ssid
        self._save_hotspot()
        await self._publish_network()

    def _save_hotspot(self) -> None:
        h = self._hotspot
        self.store.put("hotspot", {"auto": h.auto, "ssid": h.ssid, "password": h.password})

    # --- display --------------------------------------------------------------------------

    def _display_settings(self) -> DisplaySettings:
        return DisplaySettings.model_validate(self.store.get("display"))

    async def display(self) -> DisplayState:
        return DisplayState(**self._display_settings().model_dump(), hardware_backlight=True)

    async def update_display(self, update: DisplayUpdate) -> DisplayState:
        settings = self._display_settings()
        if update.timeout_s is not None:
            if update.timeout_s not in SCREEN_TIMEOUTS:
                raise ApiError("display.invalid_timeout", allowed=list(SCREEN_TIMEOUTS))
            settings.timeout_s = update.timeout_s
        if update.theme is not None:
            settings.theme = update.theme
        if update.brightness is not None:
            # Brightness belongs to the theme in effect, so red keeps its own (low) level.
            if settings.theme == Theme.RED:
                settings.red_brightness = update.brightness
            else:
                settings.brightness = update.brightness
        if update.orientation is not None:
            settings.orientation = update.orientation
        if update.language is not None:
            settings.language = update.language
        self.store.put("display", settings.model_dump(mode="json"))
        state = await self.display()
        self.events.publish("display", state)
        return state

    # --- system ---------------------------------------------------------------------------

    async def about(self) -> About:
        return About(
            indica=self._installed,
            phd2="2.6.13",
            indi=self._services[ServiceId.INDI].version,
            os="Raspberry Pi OS Lite (64-bit), Debian 13",
            board="Raspberry Pi 5 Model B",
            ram_mb=self._vitals.mem_total_mb,
            hostname=HOSTNAME,
        )

    def _online(self) -> bool:
        return self._access().mode in ("wifi", "ethernet")

    async def updates(self) -> UpdatesState:
        releases = [
            r.model_copy(update={"installed": r.version == self._installed, "latest": i == 0})
            for i, r in enumerate(_RELEASES)
        ]
        return UpdatesState(
            installed=self._installed,
            releases=releases,
            system_packages=self._system_packages,
            last_checked=self._last_checked,
            online=self._online(),
        )

    async def check_updates(self) -> UpdatesState:
        if not self._online():
            raise ApiError("system.offline", 503)
        await self._sleep(1.5)
        self._last_checked = _now()
        state = await self.updates()
        self.events.publish("updates", state)
        return state

    async def install(self, request: InstallRequest) -> Job:
        if any(j.state == JobState.RUNNING for j in self._jobs.values()):
            raise ApiError("system.job_running", 409)
        busy = self._phd2_busy()
        if busy and not request.force:
            raise ApiError("system.phd2_busy", 409, state=busy.value)
        if not self._online():
            raise ApiError("system.offline", 503)
        if request.system:
            if self._system_packages == 0:
                raise ApiError("system.up_to_date")
            job = self._new_job("update-system", ["download", "install"])
            self._spawn(self._run_system_update(job))
            return job
        if request.release is None:
            raise ApiError("system.release_required")
        if request.release not in {r.version for r in _RELEASES}:
            raise ApiError("system.release_not_found", 404, release=request.release)
        if request.release == self._installed:
            raise ApiError("system.already_installed", release=request.release)
        job = self._new_job("update-release", ["download", "install", "restart"])
        self._spawn(self._run_release_update(job, request.release))
        return job

    def _new_job(self, kind: str, steps: list[str]) -> Job:
        job = Job(
            id=uuid.uuid4().hex[:12], kind=kind, state=JobState.RUNNING, steps=[JobStep(id=s) for s in steps]
        )
        self._jobs[job.id] = job
        self.events.publish("job", job)
        return job

    async def _run_steps(self, job: Job, lines: dict[str, list[str]]) -> None:
        for step in job.steps:
            step.state = "running"
            self.events.publish("job", job)
            for line in lines.get(step.id, []):
                await self._sleep(0.6)
                job.log.append(line)
                self.events.publish("job", job)
            step.state = "done"
        job.state = JobState.DONE
        self.events.publish("job", job)

    async def _run_release_update(self, job: Job, version: str) -> None:
        await self._run_steps(
            job,
            {
                "download": [
                    f"Fetching manifest for Indica {version}",
                    "Verifying signature: OK",
                    "Downloading 6 packages (38.2 MB)",
                ],
                "install": [
                    "Updating version pins",
                    "Installing indica-server, indica-webui, indi-core",
                    "Setting up packages",
                ],
                "restart": ["Restarting indica-web", "Restarting indica-indi"],
            },
        )
        self._installed = version
        self.events.publish("updates", await self.updates())

    async def _run_system_update(self, job: Job) -> None:
        await self._run_steps(
            job,
            {
                "download": [f"Downloading {self._system_packages} packages"],
                "install": [
                    "Unpacking",
                    "Setting up packages",
                    "Kernel and firmware held at tested versions",
                ],
            },
        )
        self._system_packages = 0
        job.reboot_required = True
        self.events.publish("job", job)
        self.events.publish("updates", await self.updates())

    async def job(self, job_id: str) -> Job:
        try:
            return self._jobs[job_id]
        except KeyError:
            raise ApiError("job.not_found", 404, id=job_id) from None

    async def power(self, action: str) -> None:
        self.events.publish("power", {"action": action, "state": "started"})
        if action == "reboot":
            self._spawn(self._finish_reboot())

    async def _finish_reboot(self) -> None:
        await self._sleep(5)
        self._started = _now()
        for svc in self._services.values():
            svc.state = ServiceState.RUNNING
            svc.since = _now()
        self.events.publish("power", {"action": "reboot", "state": "done"})
        self.events.publish("status", await self.status())

    async def password(self) -> PasswordState:
        return PasswordState(set="hash" in self.store.get("web_password"))

    async def set_password(self, password: str | None) -> PasswordState:
        if password is None:
            self.store.delete("web_password")
        else:
            self.store.put("web_password", {"hash": hash_password(password)})
        return await self.password()

    async def factory_reset(self, keep_network: bool) -> Job:
        if any(j.state == JobState.RUNNING for j in self._jobs.values()):
            raise ApiError("system.job_running", 409)
        job = self._new_job("factory-reset", ["stop", "reset", "restart"])
        self._spawn(self._run_factory_reset(job, keep_network))
        return job

    async def _run_factory_reset(self, job: Job, keep_network: bool) -> None:
        await self._run_steps(
            job,
            {
                "stop": ["Stopping PHD2 and INDI"],
                "reset": ["Resetting Indica, PHD2 and INDI settings", "Deleting dark libraries"]
                + ([] if keep_network else ["Removing saved networks"]),
                "restart": ["Starting services"],
            },
        )
        self.store.delete("display")
        self.store.delete("web_password")
        if not keep_network:
            self._profiles.clear()
            self._current = None
            self._hotspot = Hotspot(
                enabled=True,
                auto=True,
                ssid="Indica-3F2A",
                password=_random_password(),
                address=HOTSPOT_ADDRESS,
            )
            self._save_hotspot()
        self.events.publish("display", await self.display())
        await self._publish_network()


def _random_password(length: int = 10) -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))
