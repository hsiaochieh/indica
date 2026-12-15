from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from indica.console.app import create_app
from indica.console.events import EventBus
from indica.console.simulated import SimulatedBackend
from indica.console.store import StateStore, verify_password


@pytest.fixture
def backend(tmp_path: Path) -> SimulatedBackend:
    return SimulatedBackend(EventBus(), StateStore(tmp_path / "console.json"), speed=0)


@pytest.fixture
def client(backend: SimulatedBackend) -> Iterator[TestClient]:
    with TestClient(create_app(backend)) as c:
        yield c


def wait_for(predicate, timeout: float = 2.0):
    """Background jobs run on the app's event loop; poll until they settle."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(0.02)
    raise AssertionError("condition not met in time")


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_status_reports_services_vitals_and_access(client: TestClient) -> None:
    body = client.get("/api/status").json()
    states = {s["id"]: s["state"] for s in body["services"]}
    assert states == {"phd2": "running", "indi": "failed", "web": "running"}
    assert body["vitals"]["memTotalMb"] == 4096
    assert body["access"]["mode"] == "wifi"
    assert body["access"]["urls"] == ["http://192.168.1.42", "http://indica.local"]


def test_restart_brings_failed_service_back(client: TestClient) -> None:
    assert client.post("/api/services/indi/restart").status_code == 202

    def indi_running():
        services = client.get("/api/status").json()["services"]
        return next(s for s in services if s["id"] == "indi")["state"] == "running"

    wait_for(indi_running)


def test_unknown_service_is_rejected(client: TestClient) -> None:
    response = client.post("/api/services/nope/restart")
    assert response.status_code == 422
    assert error_code(response) == "request.invalid"


def test_connect_with_wrong_password_fails(client: TestClient) -> None:
    response = client.post("/api/network/connect", json={"ssid": "Observatory", "password": "wrong-pass"})
    assert response.status_code == 401
    assert error_code(response) == "network.auth_failed"


def test_connect_requires_password_for_secure_network(client: TestClient) -> None:
    response = client.post("/api/network/connect", json={"ssid": "Observatory"})
    assert error_code(response) == "network.password_required"


def test_connect_switches_network(client: TestClient) -> None:
    response = client.post("/api/network/connect", json={"ssid": "Observatory", "password": "telescope1"})
    assert response.status_code == 204
    state = client.get("/api/network").json()
    assert [c["name"] for c in state["connections"]] == ["Observatory"]
    observatory = next(n for n in state["networks"] if n["ssid"] == "Observatory")
    assert observatory["saved"] and observatory["connected"]


def test_open_network_needs_no_password(client: TestClient) -> None:
    assert client.post("/api/network/connect", json={"ssid": "StarParty-Guest"}).status_code == 204


def test_static_ip_is_validated(client: TestClient) -> None:
    url = "/api/network/connections/wifi:HomeWiFi/ipv4"
    bad = client.put(url, json={"method": "manual", "address": "192.168.1.300", "prefix": 24})
    assert error_code(bad) == "network.invalid_address"
    assert bad.json()["error"]["params"] == {"field": "address"}

    outside = client.put(
        url, json={"method": "manual", "address": "192.168.1.50", "prefix": 24, "gateway": "10.0.0.1"}
    )
    assert error_code(outside) == "network.gateway_outside_subnet"

    ok = client.put(
        url,
        json={
            "method": "manual",
            "address": "192.168.1.50",
            "prefix": 24,
            "gateway": "192.168.1.1",
            "dns": ["1.1.1.1"],
        },
    )
    assert ok.status_code == 204
    assert client.get("/api/status").json()["access"]["urls"][0] == "http://192.168.1.50"


def test_hotspot_replaces_wifi_and_back(client: TestClient) -> None:
    assert client.patch("/api/network/hotspot", json={"enabled": True}).status_code == 204
    access = client.get("/api/status").json()["access"]
    assert access["mode"] == "hotspot"
    assert access["urls"] == ["http://10.42.0.1"]
    assert access["hotspotSsid"] == "Indica-3F2A"
    assert client.get("/api/network").json()["connections"] == []

    client.patch("/api/network/hotspot", json={"enabled": False})
    assert client.get("/api/status").json()["access"]["mode"] == "wifi"


def test_hotspot_password_minimum_length(client: TestClient) -> None:
    response = client.patch("/api/network/hotspot", json={"password": "short"})
    assert response.status_code == 422


def test_red_theme_keeps_its_own_brightness(client: TestClient) -> None:
    client.patch("/api/display", json={"brightness": 70})
    client.patch("/api/display", json={"theme": "red", "brightness": 10})
    state = client.patch("/api/display", json={"theme": "dark"}).json()
    assert state["brightness"] == 70
    assert state["redBrightness"] == 10


def test_display_settings_persist(backend: SimulatedBackend, client: TestClient, tmp_path: Path) -> None:
    client.patch("/api/display", json={"language": "zh-TW", "timeoutS": 60})
    reloaded = StateStore(tmp_path / "console.json").get("display")
    assert reloaded["language"] == "zh-TW"
    assert reloaded["timeout_s"] == 60


def test_invalid_timeout_and_brightness(client: TestClient) -> None:
    assert error_code(client.patch("/api/display", json={"timeoutS": 42})) == "display.invalid_timeout"
    assert client.patch("/api/display", json={"brightness": 0}).status_code == 422


def test_update_refused_while_guiding_unless_forced(client: TestClient) -> None:
    refused = client.post("/api/system/updates/install", json={"release": "0.2.0"})
    assert refused.status_code == 409
    assert refused.json()["error"] == {"code": "system.phd2_busy", "params": {"state": "Guiding"}}

    job = client.post("/api/system/updates/install", json={"release": "0.2.0", "force": True}).json()
    assert job["kind"] == "update-release"
    done = wait_for(lambda: (j := client.get(f"/api/jobs/{job['id']}").json())["state"] == "done" and j)
    assert [s["state"] for s in done["steps"]] == ["done", "done", "done"]
    assert client.get("/api/system/updates").json()["installed"] == "0.2.0"


def test_system_update_requires_reboot(client: TestClient) -> None:
    job = client.post("/api/system/updates/install", json={"system": True, "force": True}).json()
    done = wait_for(lambda: (j := client.get(f"/api/jobs/{job['id']}").json())["state"] == "done" and j)
    assert done["rebootRequired"] is True
    assert client.get("/api/system/updates").json()["systemPackages"] == 0


def test_updates_need_internet(client: TestClient) -> None:
    client.patch("/api/network/hotspot", json={"enabled": True})
    response = client.post("/api/system/updates/check")
    assert response.status_code == 503
    assert error_code(response) == "system.offline"


def test_web_password_set_and_clear(client: TestClient, tmp_path: Path) -> None:
    assert client.get("/api/system/web-password").json() == {"set": False}
    assert client.put("/api/system/web-password", json={"password": "short"}).status_code == 422
    assert client.put("/api/system/web-password", json={"password": "m31-andromeda"}).json() == {"set": True}
    stored = StateStore(tmp_path / "console.json").get("web_password")["hash"]
    assert verify_password("m31-andromeda", stored)
    assert not verify_password("wrong", stored)
    assert client.delete("/api/system/web-password").json() == {"set": False}


def test_factory_reset_can_drop_network(client: TestClient) -> None:
    client.patch("/api/display", json={"theme": "red"})
    job = client.post("/api/system/factory-reset", json={"keepNetwork": False}).json()
    wait_for(lambda: client.get(f"/api/jobs/{job['id']}").json()["state"] == "done")
    assert client.get("/api/display").json()["theme"] == "dark"
    assert client.get("/api/status").json()["access"]["mode"] == "hotspot"


def test_events_start_with_snapshots(client: TestClient) -> None:
    with client.websocket_connect("/api/events") as ws:
        types = [ws.receive_json()["type"] for _ in range(4)]
        assert types == ["status", "network", "display", "updates"]
        client.patch("/api/display", json={"theme": "light"})
        event = ws.receive_json()
        assert event["type"] == "display"
        assert event["data"]["theme"] == "light"


def test_spa_fallback_serves_index(backend: SimulatedBackend, tmp_path: Path) -> None:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>console</html>")
    (static / "app.js").write_text("console.log(1)")
    with TestClient(create_app(backend, static_dir=static)) as c:
        assert c.get("/network").text == "<html>console</html>"
        assert c.get("/app.js").text == "console.log(1)"
        assert c.get("/../secret").text == "<html>console</html>"
