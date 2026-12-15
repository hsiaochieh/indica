"""API models for the console API (JSON in camelCase)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# --- Status -------------------------------------------------------------------------------


class ServiceId(StrEnum):
    PHD2 = "phd2"
    INDI = "indi"
    WEB = "web"


class ServiceState(StrEnum):
    RUNNING = "running"
    STARTING = "starting"
    DEGRADED = "degraded"
    STOPPED = "stopped"
    FAILED = "failed"


class Phd2AppState(StrEnum):
    STOPPED = "Stopped"
    SELECTED = "Selected"
    CALIBRATING = "Calibrating"
    GUIDING = "Guiding"
    LOST_LOCK = "LostLock"
    PAUSED = "Paused"
    LOOPING = "Looping"


class ServiceDetail(ApiModel):
    """Service-specific live detail shown on the status card."""

    phd2_state: Phd2AppState | None = None
    rms_arcsec: float | None = None
    drivers_running: int | None = None
    drivers_total: int | None = None
    failing_driver: str | None = None
    clients: int | None = None


class Service(ApiModel):
    id: ServiceId
    installed: bool = True
    state: ServiceState
    since: datetime
    version: str
    detail: ServiceDetail = Field(default_factory=ServiceDetail)
    log_tail: list[str] = Field(default_factory=list)


class Vitals(ApiModel):
    cpu_temp_c: float
    load1: float
    mem_used_mb: int
    mem_total_mb: int
    disk_used_gb: float
    disk_total_gb: float
    uptime_s: int


class AccessInfo(ApiModel):
    """How to reach the web app, for the QR codes on the Status tab."""

    hostname: str
    mode: Literal["wifi", "ethernet", "hotspot", "offline"]
    urls: list[str]
    hotspot_ssid: str | None = None
    hotspot_password: str | None = None


class Status(ApiModel):
    services: list[Service]
    vitals: Vitals
    access: AccessInfo


# --- Network ------------------------------------------------------------------------------


class Ipv4Method(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


class Ipv4Config(ApiModel):
    method: Ipv4Method
    address: str | None = None
    prefix: int | None = Field(default=None, ge=1, le=32)
    gateway: str | None = None
    dns: list[str] = Field(default_factory=list)


class Connection(ApiModel):
    id: str
    kind: Literal["wifi", "ethernet"]
    name: str
    connected: bool
    signal: int | None = None
    address: str | None = None
    prefix: int | None = None
    gateway: str | None = None
    ipv4: Ipv4Config


class WifiNetwork(ApiModel):
    ssid: str
    signal: int = Field(ge=0, le=100)
    secure: bool
    saved: bool
    connected: bool


class HotspotClient(ApiModel):
    mac: str
    ip: str | None = None
    name: str | None = None
    signal_dbm: int | None = None
    connected_s: int | None = None


class Hotspot(ApiModel):
    enabled: bool
    auto: bool
    ssid: str
    password: str
    address: str
    clients: list[HotspotClient] = Field(default_factory=list)


class NetworkState(ApiModel):
    connections: list[Connection]
    networks: list[WifiNetwork]
    scanning: bool
    hotspot: Hotspot


class ConnectRequest(ApiModel):
    ssid: str = Field(min_length=1, max_length=32)
    password: str | None = Field(default=None, max_length=63)
    autoconnect: bool = True


class HotspotUpdate(ApiModel):
    enabled: bool | None = None
    auto: bool | None = None
    ssid: str | None = Field(default=None, min_length=1, max_length=32)
    password: str | None = Field(default=None, min_length=8, max_length=63)


# --- Display ------------------------------------------------------------------------------


class Theme(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    RED = "red"


class Orientation(StrEnum):
    PORTRAIT = "portrait"
    PORTRAIT_FLIPPED = "portrait-flipped"


class Language(StrEnum):
    EN = "en"
    ZH_TW = "zh-TW"


SCREEN_TIMEOUTS = (0, 60, 300, 900)
MIN_BRIGHTNESS = 5


class DisplaySettings(ApiModel):
    theme: Theme = Theme.DARK
    brightness: int = Field(default=60, ge=MIN_BRIGHTNESS, le=100)
    red_brightness: int = Field(default=15, ge=MIN_BRIGHTNESS, le=100)
    timeout_s: int = 300
    orientation: Orientation = Orientation.PORTRAIT
    language: Language = Language.EN


class DisplayState(DisplaySettings):
    hardware_backlight: bool


class ScreenRequest(ApiModel):
    on: bool


class DisplayUpdate(ApiModel):
    theme: Theme | None = None
    brightness: int | None = Field(default=None, ge=MIN_BRIGHTNESS, le=100)
    timeout_s: int | None = None
    orientation: Orientation | None = None
    language: Language | None = None


# --- System -------------------------------------------------------------------------------


class Release(ApiModel):
    version: str
    date: str
    channel: Literal["stable", "beta"]
    phd2: str
    indi: str
    notes: str
    installed: bool = False
    latest: bool = False


class UpdatesState(ApiModel):
    installed: str
    releases: list[Release]
    system_packages: int
    last_checked: datetime | None
    online: bool


class InstallRequest(ApiModel):
    release: str | None = None
    system: bool = False
    force: bool = False


class About(ApiModel):
    indica: str
    phd2: str
    indi: str
    os: str
    board: str
    ram_mb: int
    hostname: str


class PasswordState(ApiModel):
    set: bool


class PasswordUpdate(ApiModel):
    password: str = Field(min_length=8, max_length=128)


class FactoryResetRequest(ApiModel):
    keep_network: bool = True


class PowerRequest(ApiModel):
    action: Literal["reboot", "shutdown"]


class JobState(StrEnum):
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class JobStep(ApiModel):
    id: str
    state: Literal["pending", "running", "done", "failed"] = "pending"


class Job(ApiModel):
    id: str
    kind: Literal["update-release", "update-system", "factory-reset"]
    state: JobState
    steps: list[JobStep]
    log: list[str] = Field(default_factory=list)
    reboot_required: bool = False
    error: str | None = None


# --- Events -------------------------------------------------------------------------------


class Event(ApiModel):
    type: Literal["status", "network", "display", "updates", "job", "power", "screen"]
    data: dict
