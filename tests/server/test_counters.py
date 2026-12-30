"""Peaks and clips counted on the server (issue #68), as the clients get them."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE
from tracks_dsp_controller.server.app import create_app
from tracks_dsp_controller.server.settings import DspSpec, ServerConfig

from .test_multi_dsp import wait_all_online
from .test_server import login, receive_until, request


@pytest.fixture
def hot(tmp_path: Path) -> Iterator[TestClient]:
    """Two DSPs whose In A clips without end."""
    (tmp_path / "index.html").write_text("<!doctype html><title>UI</title>")
    config = ServerConfig(
        [DspSpec("main", "demo"), DspSpec("delay", "demo", model="206")],
        pin="4321",
        view_pin="999999",
        meter_rate_hz=10,
        demo_scenario="clipping",
    )
    app = create_app(config, DEFAULT_PROFILE, web_dir=tmp_path)
    with TestClient(app) as client:
        wait_all_online(app.state.ctx)
        yield client


def next_counters(
    ws: WebSocketTestSession, until: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    for _ in range(20):
        message = receive_until(ws, "counters")
        if until(message):
            return message
    raise AssertionError("no such counters message")


def in_a_clipped(message: dict[str, Any]) -> bool:
    return bool(message["inputs"][0]["clip"]["total_s"] > 0)


def test_every_client_gets_the_same_counters_and_a_new_one_gets_them_at_once(
    hot: TestClient,
) -> None:
    login(hot, "Alice")
    with hot.websocket_connect("/ws?device=main") as alice:
        told = next_counters(alice, in_a_clipped)
        assert (len(told["inputs"]), len(told["outputs"])) == (4, 8)
        assert told["inputs"][0]["clip"]["count"] == 1  # it never stops: one clip
        assert told["inputs"][0]["peak_db"] >= 12
        assert told["inputs"][0]["by"] is None
        login(hot, "Bob")
        with hot.websocket_connect("/ws?device=main") as bob:
            first = receive_until(bob, "counters")
            assert first["inputs"][0]["clip"]["count"] == 1
            assert first["inputs"][0]["since"] == told["inputs"][0]["since"]


def test_reset_is_told_to_every_client_of_that_dsp_only(hot: TestClient) -> None:
    login(hot, "Alice")
    with hot.websocket_connect("/ws?device=main") as alice:
        login(hot, "Bob")
        with (
            hot.websocket_connect("/ws?device=main") as bob,
            hot.websocket_connect("/ws?device=delay") as delay,
        ):
            next_counters(alice, in_a_clipped)
            reset = {"type": "counters.reset", "req": 1, "channels": ["inputs.0"]}
            assert request(alice, reset)["ok"]
            told = next_counters(bob, lambda m: m["inputs"][0]["by"] == "Alice")
            assert told["inputs"][1]["by"] is None
            assert request(bob, {"type": "counters.reset", "req": 2})["ok"]
            told = next_counters(alice, lambda m: m["inputs"][1]["by"] == "Bob")
            assert {channel["by"] for channel in told["outputs"]} == {"Bob"}
            other = next_counters(delay, in_a_clipped)
            assert (len(other["inputs"]), len(other["outputs"])) == (2, 6)
            assert {channel["by"] for channel in other["inputs"]} == {None}


def test_reset_is_refused(hot: TestClient) -> None:
    login(hot)
    with hot.websocket_connect("/ws") as ws:
        for channels in ("inputs.0", [0], ["inputs.9"], ["inputs.0.mute"], {}):
            message = {"type": "counters.reset", "req": 1, "channels": channels}
            assert request(ws, message)["error"] == "invalid"
        assert request(ws, {"type": "screen.lock", "req": 2})["ok"]
        assert request(ws, {"type": "counters.reset", "req": 3})["error"] == "screen_locked"
    guest = hot.post("/api/login", json={"pin": "999999", "name": "Guest"})
    assert guest.status_code == 200
    with hot.websocket_connect("/ws") as ws:
        assert request(ws, {"type": "counters.reset", "req": 4})["error"] == "read_only"
        assert receive_until(ws, "counters")["inputs"][0]["by"] is None


def test_the_sliding_period_is_a_setting_of_the_dsp(hot: TestClient) -> None:
    login(hot, "Alice")
    with hot.websocket_connect("/ws?device=main") as alice:
        assert receive_until(alice, "hello")["settings"]["counters_window_s"] == 300
        login(hot, "Bob")
        with hot.websocket_connect("/ws?device=main") as bob:
            for asked, got in ((120, 120), (5, 60), (86400, 3600)):
                message = {"type": "settings.set", "req": 1, "counters_window_s": asked}
                assert request(alice, message)["ok"]
                told = receive_until(bob, "settings")
                assert told["counters_window_s"] == got
                assert told["meter_rate_hz"] == 10  # the other setting stays
        with hot.websocket_connect("/ws?device=delay") as delay:
            assert receive_until(delay, "hello")["settings"]["counters_window_s"] == 300
        told = next_counters(alice, in_a_clipped)
        assert told["inputs"][0]["recent"]["clip"]["count"] == 1
