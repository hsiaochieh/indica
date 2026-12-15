"""Running system commands. Tests replace the runner with a fake."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol


@dataclass
class Result:
    code: int
    out: str
    err: str

    @property
    def ok(self) -> bool:
        return self.code == 0


class Runner(Protocol):
    async def __call__(self, *args: str, timeout: float = 20.0) -> Result: ...


async def run(*args: str, timeout: float = 20.0) -> Result:
    """Run a command without a shell and capture its output."""
    try:
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
    except FileNotFoundError:
        return Result(127, "", f"{args[0]}: not found")
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return Result(124, "", f"{args[0]}: timed out after {timeout:.0f} s")
    return Result(proc.returncode or 0, out.decode(errors="replace"), err.decode(errors="replace"))
