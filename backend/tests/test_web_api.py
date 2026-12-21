from __future__ import annotations

import contextlib
import socket
import threading
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from indica.web.app import create_app

GREETING = b"RFB 003.008\n"


@pytest.fixture
def vnc() -> Iterator[tuple[str, int]]:
    """A stand-in for wayvnc: sends the RFB greeting, then echoes what it receives."""
    server = socket.create_server(("127.0.0.1", 0))
    stop = threading.Event()

    def serve() -> None:
        server.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = server.accept()
            except TimeoutError:
                continue
            with conn, contextlib.suppress(OSError):  # health checks connect and hang up
                conn.sendall(GREETING)
                while data := conn.recv(4096):
                    conn.sendall(data)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    yield server.getsockname()
    stop.set()
    thread.join(1)
    server.close()


def free_port() -> tuple[str, int]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()


def test_desktop_relays_vnc_both_ways(vnc: tuple[str, int]) -> None:
    client = TestClient(create_app(vnc=vnc, phd2=free_port()))
    with client.websocket_connect("/api/phd2/desktop", subprotocols=["binary"]) as ws:
        assert ws.accepted_subprotocol == "binary"
        assert ws.receive_bytes() == GREETING
        ws.send_bytes(b"RFB 003.008\n")
        assert ws.receive_bytes() == b"RFB 003.008\n"


def test_desktop_closes_when_vnc_is_down() -> None:
    client = TestClient(create_app(vnc=free_port(), phd2=free_port()))
    with client.websocket_connect("/api/phd2/desktop") as ws, pytest.raises(WebSocketDisconnect) as closed:
        ws.receive_bytes()
    assert closed.value.code == 1011


def test_health_and_phd2_status_report_the_desktop(vnc: tuple[str, int]) -> None:
    up = TestClient(create_app(vnc=vnc, phd2=free_port()))
    assert up.get("/healthz").json() == {"ok": True, "phd2Desktop": True}
    assert up.get("/api/phd2").json() == {"state": None, "desktop": True}

    down = TestClient(create_app(vnc=free_port(), phd2=free_port()))
    assert down.get("/healthz").json() == {"ok": True, "phd2Desktop": False}


def test_serves_the_web_app_with_spa_fallback(tmp_path) -> None:
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "app.js").write_text("js")
    client = TestClient(create_app(static_dir=tmp_path, vnc=free_port(), phd2=free_port()))
    assert client.get("/app.js").text == "js"
    assert client.get("/phd2").text == "<html>app</html>"
    assert client.get("/../etc/passwd").text == "<html>app</html>"


def test_clipboard_is_set_on_phd2s_display(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("INDICA_PHD2_RUNTIME", "/run/test-phd2")
    # Like wl-copy, leaves a process behind; the request must not wait for it.
    script = f'cat > {tmp_path}/text; echo "$XDG_RUNTIME_DIR $WAYLAND_DISPLAY" > {tmp_path}/env; sleep 5 &'
    client = TestClient(create_app(vnc=free_port(), phd2=free_port(), wl_copy=("sh", "-c", script)))
    started = time.monotonic()
    response = client.put("/api/phd2/clipboard", json={"text": "測試 µm"})
    assert response.status_code == 204
    assert "content-type" not in response.headers  # no body: nothing for the page to parse
    assert time.monotonic() - started < 2
    assert (tmp_path / "text").read_text() == "測試 µm"
    assert (tmp_path / "env").read_text() == "/run/test-phd2 wayland-0\n"


@pytest.mark.parametrize("command", [("false",), ("/nonexistent/wl-copy",)])
def test_clipboard_reports_when_it_cannot_be_set(command: tuple[str, ...]) -> None:
    client = TestClient(create_app(vnc=free_port(), phd2=free_port(), wl_copy=command))
    response = client.put("/api/phd2/clipboard", json={"text": "x"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "phd2.clipboard_unavailable"


def test_clipboard_rejects_empty_and_huge_text() -> None:
    client = TestClient(create_app(vnc=free_port(), phd2=free_port(), wl_copy=("true",)))
    assert client.put("/api/phd2/clipboard", json={"text": ""}).status_code == 422
    assert client.put("/api/phd2/clipboard", json={"text": "x" * 100_001}).status_code == 422
