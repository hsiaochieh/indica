"""The interface between the console API and the system it controls.

``SimulatedBackend`` implements it for development; a Linux implementation (systemd, NetworkManager,
sysfs backlight, update helpers) implements it on the Pi.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .events import EventBus
from .models import (
    About,
    ConnectRequest,
    DisplayState,
    DisplayUpdate,
    HotspotUpdate,
    InstallRequest,
    Ipv4Config,
    Job,
    NetworkState,
    PasswordState,
    ServiceId,
    Status,
    UpdatesState,
)


class ConsoleBackend(ABC):
    """Everything the console can see and do. Methods raise ``ApiError`` on failure.

    State changes are also published on ``events`` so that every open console sees them.
    """

    def __init__(self, events: EventBus) -> None:
        self.events = events

    async def start(self) -> None:  # noqa: B027 - optional hook
        """Start background work (polling, simulation)."""

    async def stop(self) -> None:  # noqa: B027 - optional hook
        """Stop background work."""

    # Status
    @abstractmethod
    async def status(self) -> Status: ...

    @abstractmethod
    async def restart_service(self, service: ServiceId) -> None: ...

    # Network
    @abstractmethod
    async def network(self) -> NetworkState: ...

    @abstractmethod
    async def scan(self) -> None: ...

    @abstractmethod
    async def connect(self, request: ConnectRequest) -> None: ...

    @abstractmethod
    async def disconnect(self, connection_id: str) -> None: ...

    @abstractmethod
    async def forget(self, ssid: str) -> None: ...

    @abstractmethod
    async def set_ipv4(self, connection_id: str, config: Ipv4Config) -> None: ...

    @abstractmethod
    async def update_hotspot(self, update: HotspotUpdate) -> None: ...

    # Display
    @abstractmethod
    async def display(self) -> DisplayState: ...

    @abstractmethod
    async def update_display(self, update: DisplayUpdate) -> DisplayState: ...

    async def set_screen(self, on: bool) -> None:  # noqa: B027 - optional: no-op without a backlight
        """Turn the panel off (screen timeout) or back on."""

    # System
    @abstractmethod
    async def about(self) -> About: ...

    @abstractmethod
    async def updates(self) -> UpdatesState: ...

    @abstractmethod
    async def check_updates(self) -> UpdatesState: ...

    @abstractmethod
    async def install(self, request: InstallRequest) -> Job: ...

    @abstractmethod
    async def job(self, job_id: str) -> Job: ...

    @abstractmethod
    async def power(self, action: str) -> None: ...

    @abstractmethod
    async def password(self) -> PasswordState: ...

    @abstractmethod
    async def set_password(self, password: str | None) -> PasswordState: ...

    @abstractmethod
    async def factory_reset(self, keep_network: bool) -> Job: ...
