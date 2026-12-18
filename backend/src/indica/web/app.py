"""FastAPI application for the web backend.

Production: indica-web.service on port 80 (all interfaces), serving the web app's static build
(``INDICA_WEB_STATIC``). Development: run by docker compose; the Vite dev server proxies ``/api``.

PHD2's desktop: the web app's noVNC client opens the WebSocket ``/api/phd2/desktop``, and this
backend relays its bytes to wayvnc, which listens on 127.0.0.1 only (``INDICA_VNC``, default
127.0.0.1:5900). VNC itself is never exposed on the network.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from ..console.linux.services import probe_phd2
from .models import Phd2Status

log = logging.getLogger(__name__)


def _address(value: str, default_port: int) -> tuple[str, int]:
    host, _, port = value.rpartition(":")
    return (host, int(port)) if host else (value, default_port)


async def _reachable(address: tuple[str, int], timeout: float = 1.0) -> bool:
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(*address), timeout)
    except (OSError, TimeoutError):
        return False
    writer.close()
    return True


def create_app(
    static_dir: Path | None = None,
    vnc: tuple[str, int] | None = None,
    phd2: tuple[str, int] | None = None,
) -> FastAPI:
    """Create the app. Tests pass the addresses; otherwise they come from the environment."""
    if static_dir is None and os.environ.get("INDICA_WEB_STATIC"):
        static_dir = Path(os.environ["INDICA_WEB_STATIC"])
    vnc = vnc or _address(os.environ.get("INDICA_VNC", "127.0.0.1:5900"), 5900)
    phd2 = phd2 or _address(os.environ.get("INDICA_PHD2", "127.0.0.1:4400"), 4400)

    app = FastAPI(title="Indica web API", version="0.1.0")

    @app.get("/healthz")
    async def healthz() -> dict:
        """Also reports whether the PHD2 desktop proxy reaches wayvnc."""
        return {"ok": True, "phd2Desktop": await _reachable(vnc)}

    @app.get("/api/phd2", response_model=Phd2Status, response_model_by_alias=True)
    async def phd2_status() -> Phd2Status:
        state, desktop = await asyncio.gather(probe_phd2(*phd2), _reachable(vnc))
        return Phd2Status(state=state, desktop=desktop)

    @app.websocket("/api/phd2/desktop")
    async def phd2_desktop(ws: WebSocket) -> None:
        """Relay a noVNC client to wayvnc: binary WebSocket messages <-> the VNC TCP stream."""
        requested = ws.scope.get("subprotocols", [])
        await ws.accept(subprotocol="binary" if "binary" in requested else None)
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(*vnc), 3)
        except (OSError, TimeoutError):
            log.warning("PHD2 desktop: cannot reach VNC at %s:%d", *vnc)
            await ws.close(code=1011, reason="phd2.desktop_unavailable")
            return

        async def browser_to_vnc() -> None:
            while True:
                message = await ws.receive()
                if message["type"] == "websocket.disconnect":
                    return
                data = message.get("bytes") or (message.get("text") or "").encode()
                writer.write(data)
                await writer.drain()

        async def vnc_to_browser() -> None:
            while chunk := await reader.read(65536):
                await ws.send_bytes(chunk)

        tasks = [asyncio.create_task(browser_to_vnc()), asyncio.create_task(vnc_to_browser())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, OSError, RuntimeError):
                    await task
            writer.close()
            with contextlib.suppress(RuntimeError, OSError):
                await ws.close()

    if static_dir is not None:
        root = static_dir.resolve()

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str) -> FileResponse:
            candidate = (root / path).resolve()
            if path and candidate.is_file() and candidate.is_relative_to(root):
                return FileResponse(candidate)
            return FileResponse(root / "index.html")

    return app


app = create_app()
