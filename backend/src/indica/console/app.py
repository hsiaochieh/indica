"""FastAPI application for the console API.

Production: bound to 127.0.0.1:8081 and serving the console UI's static build (``INDICA_CONSOLE_STATIC``).
Development: run by docker compose with the simulated backend; the Vite dev server proxies ``/api``.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response

from .backend import ConsoleBackend
from .errors import ApiError
from .events import EventBus
from .models import (
    About,
    ConnectRequest,
    DisplayState,
    DisplayUpdate,
    FactoryResetRequest,
    HotspotUpdate,
    InstallRequest,
    Ipv4Config,
    Job,
    NetworkState,
    PasswordState,
    PasswordUpdate,
    PowerRequest,
    ScreenRequest,
    ServiceId,
    Status,
    UpdatesState,
)
from .store import StateStore


def make_backend(kind: str, events: EventBus, state_dir: Path) -> ConsoleBackend:
    store = StateStore(state_dir / "console.json")
    if kind == "simulated":
        from .simulated import SimulatedBackend

        return SimulatedBackend(events, store)
    if kind == "linux":
        from .linux.backend import LinuxBackend, backlight_from_env

        return LinuxBackend(events, store, backlight=backlight_from_env())
    raise RuntimeError(f"Unknown INDICA_BACKEND {kind!r}; use 'simulated' or 'linux'")


def create_app(backend: ConsoleBackend | None = None, static_dir: Path | None = None) -> FastAPI:
    """Create the app. Tests pass a backend; otherwise it comes from the environment."""
    if static_dir is None and os.environ.get("INDICA_CONSOLE_STATIC"):
        static_dir = Path(os.environ["INDICA_CONSOLE_STATIC"])

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal backend
        if backend is None:
            backend = make_backend(
                os.environ.get("INDICA_BACKEND", "simulated"),
                EventBus(),
                Path(os.environ.get("INDICA_STATE_DIR", ".dev-state")),
            )
        app.state.backend = backend
        await backend.start()
        yield
        await backend.stop()

    app = FastAPI(title="Indica console API", version="0.1.0", lifespan=lifespan)

    def b() -> ConsoleBackend:
        return app.state.backend

    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse({"error": {"code": exc.code, "params": exc.params}}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
        return JSONResponse(
            {"error": {"code": "request.invalid", "params": {"fields": fields}}}, status_code=422
        )

    # --- health and status ----------------------------------------------------------------

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"ok": True}

    @app.get("/api/status", response_model=Status, response_model_by_alias=True)
    async def status() -> Status:
        return await b().status()

    @app.post("/api/services/{service}/restart", status_code=202)
    async def restart(service: ServiceId) -> Response:
        await b().restart_service(service)
        return Response(status_code=202)

    # --- network --------------------------------------------------------------------------

    @app.get("/api/network", response_model=NetworkState, response_model_by_alias=True)
    async def network() -> NetworkState:
        return await b().network()

    @app.post("/api/network/scan", status_code=202)
    async def scan() -> Response:
        await b().scan()
        return Response(status_code=202)

    @app.post("/api/network/connect", status_code=204)
    async def connect(request: ConnectRequest) -> Response:
        await b().connect(request)
        return Response(status_code=204)

    @app.post("/api/network/connections/{connection_id}/disconnect", status_code=204)
    async def disconnect(connection_id: str) -> Response:
        await b().disconnect(connection_id)
        return Response(status_code=204)

    @app.put("/api/network/connections/{connection_id}/ipv4", status_code=204)
    async def set_ipv4(connection_id: str, config: Ipv4Config) -> Response:
        await b().set_ipv4(connection_id, config)
        return Response(status_code=204)

    @app.delete("/api/network/saved/{ssid}", status_code=204)
    async def forget(ssid: str) -> Response:
        await b().forget(ssid)
        return Response(status_code=204)

    @app.patch("/api/network/hotspot", status_code=204)
    async def hotspot(update: HotspotUpdate) -> Response:
        await b().update_hotspot(update)
        return Response(status_code=204)

    # --- display --------------------------------------------------------------------------

    @app.get("/api/display", response_model=DisplayState, response_model_by_alias=True)
    async def display() -> DisplayState:
        return await b().display()

    @app.patch("/api/display", response_model=DisplayState, response_model_by_alias=True)
    async def update_display(update: DisplayUpdate) -> DisplayState:
        return await b().update_display(update)

    @app.put("/api/display/screen", status_code=204)
    async def screen(request: ScreenRequest) -> Response:
        await b().set_screen(request.on)
        return Response(status_code=204)

    # --- system ---------------------------------------------------------------------------

    @app.get("/api/system/about", response_model=About, response_model_by_alias=True)
    async def about() -> About:
        return await b().about()

    @app.get("/api/system/updates", response_model=UpdatesState, response_model_by_alias=True)
    async def updates() -> UpdatesState:
        return await b().updates()

    @app.post("/api/system/updates/check", response_model=UpdatesState, response_model_by_alias=True)
    async def check_updates() -> UpdatesState:
        return await b().check_updates()

    @app.post(
        "/api/system/updates/install", response_model=Job, response_model_by_alias=True, status_code=202
    )
    async def install(request: InstallRequest) -> Job:
        return await b().install(request)

    @app.get("/api/jobs/{job_id}", response_model=Job, response_model_by_alias=True)
    async def job(job_id: str) -> Job:
        return await b().job(job_id)

    @app.post("/api/system/power", status_code=202)
    async def power(request: PowerRequest) -> Response:
        await b().power(request.action)
        return Response(status_code=202)

    @app.get("/api/system/web-password", response_model=PasswordState, response_model_by_alias=True)
    async def password() -> PasswordState:
        return await b().password()

    @app.put("/api/system/web-password", response_model=PasswordState, response_model_by_alias=True)
    async def set_password(update: PasswordUpdate) -> PasswordState:
        return await b().set_password(update.password)

    @app.delete("/api/system/web-password", response_model=PasswordState, response_model_by_alias=True)
    async def clear_password() -> PasswordState:
        return await b().set_password(None)

    @app.post("/api/system/factory-reset", response_model=Job, response_model_by_alias=True, status_code=202)
    async def factory_reset(request: FactoryResetRequest) -> Job:
        return await b().factory_reset(request.keep_network)

    # --- events ---------------------------------------------------------------------------

    @app.websocket("/api/events")
    async def events(ws: WebSocket) -> None:
        await ws.accept()
        backend_ = b()
        async with backend_.events.subscribe() as queue:
            # Start every client with full snapshots, then stream changes.
            for type_, snapshot in (
                ("status", await backend_.status()),
                ("network", await backend_.network()),
                ("display", await backend_.display()),
                ("updates", await backend_.updates()),
            ):
                await ws.send_json({"type": type_, "data": snapshot.model_dump(mode="json", by_alias=True)})
            receiver = asyncio.create_task(_drain(ws))
            try:
                while not receiver.done():
                    getter = asyncio.create_task(queue.get())
                    done, _ = await asyncio.wait({getter, receiver}, return_when=asyncio.FIRST_COMPLETED)
                    if getter in done:
                        await ws.send_json(getter.result().model_dump(mode="json", by_alias=True))
                    else:
                        getter.cancel()
            except WebSocketDisconnect:
                pass
            finally:
                receiver.cancel()
                with suppress(asyncio.CancelledError, WebSocketDisconnect):
                    await receiver

    # --- console UI (production) ----------------------------------------------------------

    if static_dir is not None:
        root = static_dir.resolve()

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str) -> FileResponse:
            candidate = (root / path).resolve()
            if path and candidate.is_file() and candidate.is_relative_to(root):
                return FileResponse(candidate)
            return FileResponse(root / "index.html")

    return app


async def _drain(ws: WebSocket) -> None:
    """Read and ignore client messages until the socket closes."""
    while True:
        await ws.receive_text()


app = create_app()
