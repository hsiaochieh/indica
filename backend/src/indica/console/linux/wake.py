"""Wake the screen on a touch, without the browser.

While the kiosk output is powered off (wlopm --off), Chromium stops handling input: a tap is
queued and reaches the page only once the output is on again. So the page cannot wake the screen
itself; the console API watches the input devices while the screen is off and turns it back on.
The queued tap then lands on the page's sleep overlay, which swallows it.

Needs read access to /dev/input/event* (the `input` group).
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

log = logging.getLogger(__name__)

# Event types in /sys/class/input/eventN/device/capabilities/ev (a hex bitmask).
EV_KEY, EV_REL, EV_ABS = 0x01, 0x02, 0x03
WAKE_TYPES = (1 << EV_KEY) | (1 << EV_REL) | (1 << EV_ABS)

# Input this soon after the screen goes off is the tail of the tap that turned it off (the finger
# lifting off the screen-off button), not a request to wake.
GRACE_S = 1.0


def input_devices(root: Path = Path("/")) -> list[Path]:
    """Touchscreens, mice and keyboards: event devices that report touches, motion or keys.
    Switch-only devices (e.g. the HDMI jack) are left out."""
    devices = []
    for node in sorted((root / "sys/class/input").glob("event*")):
        try:
            ev = int((node / "device/capabilities/ev").read_text().split()[-1], 16)
        except (OSError, ValueError, IndexError):
            continue
        if ev & WAKE_TYPES:
            devices.append(root / "dev/input" / node.name)
    return devices


class InputWatcher:
    """Calls `on_input` once at the first input event after `start` (and its grace period), then
    stops."""

    def __init__(self, on_input: Callable[[], None], root: Path = Path("/"), grace: float = GRACE_S) -> None:
        self.on_input = on_input
        self.root = root
        self.grace = grace
        self._since = 0.0
        self._fds: list[int] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    @property
    def watching(self) -> bool:
        return bool(self._fds)

    def start(self) -> None:
        """Watch the input devices present now. Only events after this call count."""
        self.stop()
        self._loop = asyncio.get_running_loop()
        self._since = time.monotonic()
        for path in input_devices(self.root):
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError as e:
                log.warning("cannot watch %s for screen wake: %s", path, e.strerror)
                continue
            self._fds.append(fd)
            self._loop.add_reader(fd, self._ready, fd)
        if not self._fds:
            log.warning("no readable input device: only the console can wake the screen")

    def stop(self) -> None:
        for fd in self._fds:
            if self._loop and not self._loop.is_closed():
                self._loop.remove_reader(fd)
            os.close(fd)
        self._fds = []

    def _ready(self, fd: int) -> None:
        try:
            os.read(fd, 4096)
        except OSError:
            pass  # a device unplugged while watching still counts as activity
        if time.monotonic() - self._since < self.grace:
            return
        self.stop()
        self.on_input()
