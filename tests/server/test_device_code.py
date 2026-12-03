"""A DSP locked with a code, through the server: its status, and ``device.unlock``."""

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tracks_dsp_controller.device import session as session_module
from tracks_dsp_controller.server.app import AppContext, create_app
from tracks_dsp_controller.server.settings import ServerConfig
from tracks_dsp_controller.simulator import Faults, SimulatedDevice, apply_scenario

from .test_server import DEMO, P, receive_until, request


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(session_module, "WRONG_CODE_DELAY_S", 0.0)
    device = SimulatedDevice(P, device_code="A1BA")
    device.timing.default_s = 0.0
    apply_scenario("demo", device, Faults())
    config = ServerConfig(DEMO, pin="4321", view_pin="999999")
    app = create_app(config, P, web_dir=tmp_path, simulated_device=device)
    with TestClient(app) as test_client:
        ctx: AppContext = app.state.ctx
        deadline = time.monotonic() + 5
        while ctx.session.status.value != "locked" and time.monotonic() < deadline:
            time.sleep(0.02)
        yield test_client


def test_a_full_session_unlocks_the_dsp(client: TestClient) -> None:
    assert client.post("/api/login", json={"pin": "4321", "name": "FOH"}).status_code == 200
    with client.websocket_connect("/ws") as ws:
        device = receive_until(ws, "device")
        assert device["status"] == "locked"
        assert "code" not in device
        bad = request(ws, {"type": "device.unlock", "req": 1, "code": "12"})
        assert bad["error"] == "invalid"
        wrong = request(ws, {"type": "device.unlock", "req": 2, "code": "0000"})
        assert wrong["error"] == "wrong_code"
        # no control needed: giving the code writes nothing to the DSP
        assert request(ws, {"type": "device.unlock", "req": 3, "code": "a1ba"})["ok"]
        while receive_until(ws, "device")["status"] != "online":
            pass
        assert receive_until(ws, "snapshot")["state"]["preset_name"] == "Demo 3-way"
        again = request(ws, {"type": "device.unlock", "req": 4, "code": "A1BA"})
        assert again["error"] == "not_locked"


def test_a_read_only_session_cannot_unlock(client: TestClient) -> None:
    assert client.post("/api/login", json={"pin": "999999", "name": "view"}).status_code == 200
    with client.websocket_connect("/ws") as ws:
        denied = request(ws, {"type": "device.unlock", "req": 1, "code": "A1BA"})
        assert denied["error"] == "read_only"
