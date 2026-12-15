"""System information from /proc, /sys and /etc. All paths are relative to ``root`` for tests."""

from __future__ import annotations

import shutil
import socket
from pathlib import Path

from ..models import Vitals


class SysInfo:
    def __init__(self, root: Path = Path("/")) -> None:
        self.root = root

    def _read(self, path: str, default: str = "") -> str:
        try:
            return (self.root / path.lstrip("/")).read_text().strip()
        except OSError:
            return default

    def meminfo(self) -> dict[str, int]:
        values = {}
        for line in self._read("/proc/meminfo").splitlines():
            key, _, rest = line.partition(":")
            if rest.strip():
                values[key] = int(rest.split()[0])  # kB
        return values

    def vitals(self) -> Vitals:
        temp = self._read("/sys/class/thermal/thermal_zone0/temp", "0")
        load = self._read("/proc/loadavg", "0").split()[0]
        mem = self.meminfo()
        total_kb = mem.get("MemTotal", 0)
        available_kb = mem.get("MemAvailable", 0)
        disk = shutil.disk_usage(self.root)
        uptime = self._read("/proc/uptime", "0").split()[0]
        gib = 1024**3
        return Vitals(
            cpu_temp_c=round(int(temp) / 1000, 1),
            load1=float(load),
            mem_used_mb=(total_kb - available_kb) // 1024,
            mem_total_mb=total_kb // 1024,
            disk_used_gb=round((disk.total - disk.free) / gib, 1),
            disk_total_gb=round(disk.total / gib, 1),
            uptime_s=int(float(uptime)),
        )

    def os_name(self) -> str:
        for line in self._read("/etc/os-release").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip('"')
        return "Linux"

    def board(self) -> str:
        return self._read("/proc/device-tree/model").rstrip("\x00") or "Unknown board"

    def hostname(self) -> str:
        return socket.gethostname()


class Backlight:
    """A sysfs backlight, e.g. /sys/class/backlight/10-0045. Brightness is set as a percentage."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.max = int((path / "max_brightness").read_text())

    @classmethod
    def find(cls, root: Path = Path("/")) -> Backlight | None:
        base = root / "sys/class/backlight"
        for path in sorted(base.iterdir()) if base.is_dir() else []:
            try:
                return cls(path)
            except (OSError, ValueError):
                continue
        return None

    @property
    def writable(self) -> bool:
        try:
            with open(self.path / "brightness", "a"):
                return True
        except OSError:
            return False

    def set_percent(self, percent: int) -> None:
        raw = 0 if percent <= 0 else max(1, round(percent * self.max / 100))
        (self.path / "brightness").write_text(str(raw))

    def raw(self) -> int:
        return int((self.path / "brightness").read_text())
