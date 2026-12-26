"""DSPs of a server (issue #32): ``--dsp`` configuration (one DSP is just the case n = 1, and
``demo`` in place of the address simulates one), one WebSocket per DSP, per-DSP state and
meters, server-wide control, the overview of every DSP."""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tracks_dsp_controller import cli
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE
from tracks_dsp_controller.server.app import AppContext, create_app
from tracks_dsp_controller.server.settings import (
    DspSpec,
    ServerConfig,
    parse_client_dsp,
    parse_dsp,
    parse_dsps,
)

from .test_server import drain, login, receive_until, request


# --- configuration -------------------------------------------------------------------------------
def test_parse_dsp() -> None:
    assert parse_dsp("192.168.1.50") == DspSpec("dsp", "192.168.1.50")  # no name: "dsp"
    assert parse_dsp("main=192.168.1.50") == DspSpec("main", "192.168.1.50")
    assert parse_dsp("delay=206@10.0.0.7:9000/3") == DspSpec("delay", "10.0.0.7", 9000, 3, "206")
    assert parse_dsp("mon=dsp.local/12") == DspSpec("mon", "dsp.local", 9761, 12)
    assert parse_dsp("v6=[fe80::1]:9762") == DspSpec("v6", "fe80::1", 9762)
    assert parse_dsp("v6=fe80::1") == DspSpec("v6", "fe80::1")
    # the defaults come from --device-id and --model
    spec = parse_dsp("a=h", device_id=4, model="204")
    assert spec == DspSpec("a", "h", 9761, 4, "204")
    assert parse_dsp("a=408@h/9", device_id=4, model="204") == DspSpec("a", "h", 9761, 9, "408")
    # demo in place of the address: a simulated DSP
    assert parse_dsp("demo").demo
    assert parse_dsp("delay=206@demo") == DspSpec("delay", "demo", model="206")
    assert parse_dsp("x=DEMO").target == "demo"
    assert not parse_dsp("10.0.0.1").demo
    assert parse_dsp("10.0.0.1:9000").target == "10.0.0.1:9000"
    for bad, match in [
        ("", "address"),
        ("a=", "address"),
        ("a=206@", "address"),
        ("=10.0.0.1", "name"),
        ("bad name=10.0.0.1", "name"),
        ("a=h:port", "port"),
        ("a=h:0", "port"),
        ("a=h/x", "device ID"),
        ("a=h/251", "device ID"),
        ("a=306@h", "model"),
    ]:
        with pytest.raises(ValueError, match=match):
            parse_dsp(bad)
    # TDSP_DSP holds several, separated by spaces or commas; unnamed ones get dsp, dsp2…
    specs = parse_dsps(["main=10.0.0.1, delay=10.0.0.2  10.0.0.3", "10.0.0.4"])
    assert [s.name for s in specs] == ["main", "delay", "dsp", "dsp2"]
    assert parse_dsps([""]) == []


def test_config_dsps() -> None:
    assert ServerConfig().dsps == []  # the clients add them
    two = [DspSpec("main", "10.0.0.1"), DspSpec("delay", "demo")]
    assert ServerConfig(two).dsps == two  # a real DSP and a simulated one, mixed
    with pytest.raises(ValueError, match="own name"):
        ServerConfig([DspSpec("main", "a"), DspSpec("MAIN", "b")])
    with pytest.raises(ValueError, match="own name"):
        ServerConfig(parse_dsps(["dsp=10.0.0.1", "10.0.0.2"]))


def test_cli_reads_dsp_options(monkeypatch: pytest.MonkeyPatch) -> None:
    configs: list[ServerConfig] = []

    def fake_create_app(config: ServerConfig, *args: Any, **kwargs: Any) -> Any:
        configs.append(config)
        raise RuntimeError("stop here")

    monkeypatch.setattr("tracks_dsp_controller.server.app.create_app", fake_create_app)
    assert cli.main(["--dsp", "10.0.0.1"]) == 1
    assert configs[-1].dsps == [DspSpec("dsp", "10.0.0.1")]
    argv = ["--dsp", "main=10.0.0.1", "--dsp", "delay=10.0.0.2:9000/3", "--model", "206"]
    assert cli.main(argv) == 1
    assert configs[-1].dsps == [
        DspSpec("main", "10.0.0.1", model="206"),
        DspSpec("delay", "10.0.0.2", 9000, 3, "206"),
    ]
    assert cli.main(["--dsp", "demo"]) == 1
    assert configs[-1].dsps[0].demo
    assert cli.main([]) == 1  # no DSP: the clients add them
    assert configs[-1].dsps == []
    # TDSP_DSP, replaced (not extended) by --dsp
    monkeypatch.setenv("TDSP_DSP", "a=10.0.0.5 b=demo")
    assert cli.main(["serve"]) == 1
    assert [s.name for s in configs[-1].dsps] == ["a", "b"]
    assert cli.main(["--dsp", "c=10.0.0.7"]) == 1
    assert [s.name for s in configs[-1].dsps] == ["c"]


# --- two simulated DSPs -------------------------------------------------------------------------
def wait_all_online(ctx: AppContext) -> None:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if all(d.session.status.value == "online" for d in ctx.devices):
            return
        time.sleep(0.02)
    raise AssertionError("not every DSP came online")


@pytest.fixture
def two(tmp_path: Path) -> Iterator[TestClient]:
    (tmp_path / "index.html").write_text("<!doctype html><title>UI</title>")
    config = ServerConfig(
        [DspSpec("main", "demo"), DspSpec("delay", "demo", model="206")],
        pin="4321",
        view_pin="2468",
        meter_rate_hz=10,
    )
    app = create_app(config, DEFAULT_PROFILE, web_dir=tmp_path)
    with TestClient(app) as client:
        wait_all_online(app.state.ctx)
        yield client


def ctx_of(client: TestClient) -> AppContext:
    ctx: AppContext = client.app.state.ctx  # type: ignore[attr-defined]
    return ctx


def test_each_socket_controls_one_dsp(two: TestClient) -> None:
    ctx = ctx_of(two)
    main, delay = list(ctx.devices)
    assert (main.session.model_key, delay.session.model_key) == ("408", "206")
    health = two.get("/api/health").json()
    assert health["devices"] == [
        {"id": "main", "status": "online", "demo": True},
        {"id": "delay", "status": "online", "demo": True},
    ]
    assert health["demo"] is True  # every DSP is simulated
    login(two)
    with two.websocket_connect("/ws?device=delay") as ws:
        hello = receive_until(ws, "hello")
        assert hello["device_id"] == "delay"
        assert hello["profile"]["output_count"] == 6
        overview = receive_until(ws, "devices")["devices"]
        assert [(d["id"], d["status"], d["model"]) for d in overview] == [
            ("main", "online", "DSP408"),
            ("delay", "online", "DSP206"),
        ]
        assert len(receive_until(ws, "snapshot")["state"]["outputs"]) == 6
        assert receive_until(ws, "device")["model"] == "DSP206"
        assert len(receive_until(ws, "meters")["levels"]) == 8  # 2 inputs + 6 outputs
        assert request(ws, {"type": "set", "req": 1, "path": "outputs.5.mute", "value": True})["ok"]
        assert delay.store.state.outputs[5].mute
        assert len(main.store.state.outputs) == 8
        assert not main.store.state.outputs[5].mute
    # no device, or one that does not exist: the first one
    for url in ("/ws", "/ws?device=gone"):
        with two.websocket_connect(url) as ws:
            assert receive_until(ws, "hello")["device_id"] == "main"


def test_patches_stay_with_their_dsp_and_control_covers_them_all(two: TestClient) -> None:
    ctx = ctx_of(two)
    main, delay = list(ctx.devices)
    login(two, "Alice")
    alice_cookie = two.cookies["dsp408_session"]
    with two.websocket_connect("/ws?device=main") as alice:
        login(two, "Bob")
        with two.websocket_connect("/ws?device=delay") as bob:
            alice_id = receive_until(alice, "hello")["client_id"]
            bob_id = receive_until(bob, "hello")["client_id"]
            clients = receive_until(alice, "clients")
            while len(clients["clients"]) < 2:
                clients = receive_until(alice, "clients")
            assert {c["name"]: c["devices"] for c in clients["clients"]} == {
                "Alice": ["main"],
                "Bob": ["delay"],
            }

            assert request(bob, {"type": "set", "req": 1, "path": "inputs.1.mute", "value": True})[
                "ok"
            ]
            # Bob only gets the delay line's patches
            patch = receive_until(bob, "patch")
            assert {"path": "inputs.1.mute", "value": True} in patch["changes"]
            assert delay.store.state.inputs[1].mute
            assert not main.store.state.inputs[1].mute
            # a recall shows in everyone's overview
            assert request(alice, {"type": "preset.recall", "req": 2, "slot": 2})["ok"]
            overview = receive_until(bob, "devices")["devices"]
            while overview[0]["active_slot"] != 2:
                overview = receive_until(bob, "devices")["devices"]
            # the meter rate is set per DSP
            assert request(bob, {"type": "settings.set", "req": 3, "meter_rate_hz": 2})["ok"]
            assert delay.session.meter_rate_hz == 2
            assert main.session.meter_rate_hz == 10

            # Control belongs to the server: Alice, on main, makes Bob read-only on the delay
            # line too, and every socket hears of it
            assert request(alice, {"type": "lock.acquire", "req": 4})["ok"]
            assert ctx.lock.state().owner_id == alice_id
            lock = receive_until(bob, "lock")
            while lock["owner_id"] is None:
                lock = receive_until(bob, "lock")
            assert lock["owner_name"] == "Alice"
            denied = request(
                bob, {"type": "set", "req": 5, "path": "inputs.1.mute", "value": False}
            )
            assert denied["error"] == "locked"
            assert request(bob, {"type": "lock.acquire", "req": 6})["error"] == "locked"
            assert (
                request(bob, {"type": "settings.set", "req": 7, "meter_rate_hz": 4})["error"]
                == "locked"
            )
            # Alice writes to the delay line from another tab
            two.cookies.set("dsp408_session", alice_cookie)
            with two.websocket_connect("/ws?device=delay") as alice_delay:
                assert request(
                    alice_delay, {"type": "set", "req": 1, "path": "inputs.1.mute", "value": False}
                )["ok"]
            assert not delay.store.state.inputs[1].mute
            # nobody else may shut the server down while Alice has control
            ctx.hub.request_exit = lambda: None
            assert request(bob, {"type": "server.shutdown", "req": 8})["error"] == "locked"
            # the master's kick releases the control its target held
            assert request(alice, {"type": "lock.release", "req": 9})["ok"]
            assert request(bob, {"type": "lock.acquire", "req": 10})["ok"]
            assert request(alice, {"type": "master.acquire", "req": 11})["ok"]
            assert request(alice, {"type": "client.kick", "req": 12, "client_id": bob_id})["ok"]
            assert ctx.lock.state().owner_id is None


def test_logout_releases_control(two: TestClient) -> None:
    ctx = ctx_of(two)
    login(two, "Alice")
    with two.websocket_connect("/ws?device=delay") as ws:
        assert request(ws, {"type": "lock.acquire", "req": 1})["ok"]
    assert ctx.lock.state().owner_name == "Alice"
    assert two.post("/api/logout").json() == {"ok": True}
    assert ctx.lock.state().owner_id is None


# --- adding and removing DSPs while the server runs ----------------------------------------------
def test_parse_client_dsp() -> None:
    assert parse_client_dsp("10.0.0.1") == DspSpec("dsp", "10.0.0.1")
    assert parse_client_dsp("10.0.0.1", taken=["DSP", "dsp2"]).name == "dsp3"
    spec = parse_client_dsp(" 10.0.0.1:9000/3 ", name="delay", model="206", code="a1ba")
    assert spec == DspSpec("delay", "10.0.0.1", 9000, 3, "206", "A1BA")
    assert parse_client_dsp("[fe80::1%eth0]:9762").host == "fe80::1%eth0"
    assert parse_client_dsp("demo").demo
    assert parse_client_dsp("usb:2").usb
    # never a path: the server would open it and write to it
    for bad in ("usb:/dev/sda", "USB:/etc/passwd", "usb:../x", "usb:/dev/hidraw0/3"):
        with pytest.raises(ValueError, match="by its number"):
            parse_client_dsp(bad)
    for bad, match in [
        ("", "address"),
        ("two words", "host name"),
        ("http://10.0.0.1", "device ID"),
        ("h\u00f4te", "host name"),
        ("10.0.0.1:99999", "port"),
    ]:
        with pytest.raises(ValueError, match=match):
            parse_client_dsp(bad)


def test_add_and_remove_a_dsp(two: TestClient) -> None:
    ctx = ctx_of(two)
    login(two)
    with two.websocket_connect("/ws") as ws:
        assert [d["removable"] for d in receive_until(ws, "devices")["devices"]] == [False, False]
        added = request(ws, {"type": "device.add", "req": 1, "address": "demo", "model": "204"})
        assert (added["ok"], added["id"]) == (True, "dsp")
        wait_all_online(ctx)
        overview = receive_until(ws, "devices")["devices"]
        while len(overview) < 3 or overview[2]["status"] != "online":
            overview = receive_until(ws, "devices")["devices"]
        assert (overview[2]["model"], overview[2]["removable"]) == ("DSP204", True)
        device = ctx.devices.get("dsp")
        assert device is not None

        with two.websocket_connect("/ws?device=dsp") as other:
            assert receive_until(other, "hello")["device_id"] == "dsp"
            write = {"type": "set", "req": 1, "path": "outputs.0.mute", "value": True}
            assert request(other, write)["ok"]
            assert device.store.state.outputs[0].mute
            # the client on the removed DSP gets its result, then the new list, then is closed
            assert request(other, {"type": "device.remove", "req": 2, "id": "dsp"})["ok"]
            while len(receive_until(other, "devices")["devices"]) != 2:
                pass  # the overviews received before
            with pytest.raises(WebSocketDisconnect) as info:
                drain(other)
            assert info.value.code == 4404
        assert device.session.status.value == "stopped"
        assert [d.id for d in ctx.devices] == ["main", "delay"]
        with two.websocket_connect("/ws?device=dsp") as again:
            assert receive_until(again, "hello")["device_id"] == "main"
        # the name is free again
        assert request(ws, {"type": "device.add", "req": 3, "address": "demo"})["id"] == "dsp"


def test_add_and_remove_are_refused(two: TestClient) -> None:
    ctx = ctx_of(two)
    login(two, "Alice")
    with two.websocket_connect("/ws") as alice:

        def add(address: object, **extra: Any) -> str | None:
            message = {"type": "device.add", "req": 1, "address": address, **extra}
            return request(alice, message).get("error")

        def remove(device_id: object) -> str | None:
            message = {"type": "device.remove", "req": 1, "id": device_id}
            return request(alice, message).get("error")

        assert add("demo", name="MAIN") == "name_taken"
        assert add(None) == "invalid"
        assert add("demo", name=3) == "invalid"
        assert add("demo", name="bad name") == "invalid"
        assert add("demo", model="306") == "invalid"
        assert add("usb:/dev/sda") == "invalid"
        # not a host name: the DSP is unreachable, its session does not die
        assert add("a..b", name="odd") is None
        assert add("A..b:9761", name="odd2") == "device_exists"
        odd = ctx.devices.get("odd")
        assert odd is not None
        deadline = time.monotonic() + 5
        while odd.session.status.value != "offline" and time.monotonic() < deadline:
            time.sleep(0.02)
        assert odd.session.status.value == "offline"
        assert remove("odd") is None
        assert remove("main") == "invalid"  # given with --dsp
        assert remove("gone") == "invalid"
        assert remove(None) == "invalid"
        for n in range(14):
            assert add("demo", name=f"d{n}") is None
        assert add("demo") == "invalid"  # 16 at most

        login(two, "Bob")
        with two.websocket_connect("/ws") as bob:
            for take, release, error in [
                ("lock.acquire", "lock.release", "locked"),
                ("master.acquire", "master.release", "not_master"),
            ]:
                assert request(bob, {"type": take, "req": 1})["ok"]
                assert add("demo") == error
                assert remove("d0") == error
                assert request(bob, {"type": release, "req": 2})["ok"]
        assert remove("d0") is None

        guest = two.post("/api/login", json={"pin": "2468", "name": "Guest"})
        assert guest.json()["read_only"]
        with two.websocket_connect("/ws") as ws:
            for message in ({"type": "device.add", "address": "demo"},
                            {"type": "device.remove", "id": "d1"}):  # fmt: skip
                assert request(ws, {**message, "req": 1})["error"] == "read_only"


# --- no DSP ------------------------------------------------------------------------------------
@pytest.fixture
def none(tmp_path: Path) -> Iterator[TestClient]:
    (tmp_path / "index.html").write_text("<!doctype html><title>UI</title>")
    config = ServerConfig(pin="4321", view_pin="2468", meter_rate_hz=10, resync_interval_s=0.05)
    with TestClient(create_app(config, DEFAULT_PROFILE, web_dir=tmp_path)) as client:
        yield client


def test_a_server_starts_without_a_dsp(none: TestClient) -> None:
    health = none.get("/api/health").json()
    assert (health["status"], health["device_status"]) == ("ok", None)
    assert (health["devices"], health["demo"]) == ([], False)
    login(none, "Alice")
    with none.websocket_connect("/ws?device=gone") as ws:
        hello = receive_until(ws, "hello")
        assert (hello["device_id"], hello["demo"], hello["experimental"]) == (None, False, False)
        assert hello["profile"]["output_count"] == 8
        assert hello["settings"]["meter_rate_hz"] == 10
        assert receive_until(ws, "devices")["devices"] == []
        assert receive_until(ws, "clients")["clients"][0]["devices"] == []
        # what concerns a DSP is refused, what concerns the server is not
        for message in [
            {"type": "set", "path": "outputs.0.mute", "value": True},
            {"type": "preset.recall", "slot": 1},
            {"type": "preset.export"},
            {"type": "changes"},
            {"type": "settings.set", "meter_rate_hz": 5},
            {"type": "device.unlock", "code": "1234"},
            {"type": "resync"},
        ]:
            assert request(ws, {**message, "req": 1})["error"] == "no_device"
        assert request(ws, {"type": "nope", "req": 1})["error"] == "invalid"
        for kind in ("lock.acquire", "lock.release", "master.acquire", "master.release"):
            assert request(ws, {"type": kind, "req": 1})["ok"]


def follow(ws: Any, device_id: str | None) -> None:
    """Read until the server says this socket is on ``device_id``, and lists its DSPs so
    (``request`` keeps older messages, which come first)."""
    while receive_until(ws, "hello")["device_id"] != device_id:
        pass
    ids = [device_id] if device_id else []
    while [d["id"] for d in receive_until(ws, "devices")["devices"]] != ids:
        pass


def test_the_first_dsp_goes_to_every_client_and_the_last_one_leaves_them_without(
    none: TestClient,
) -> None:
    ctx = ctx_of(none)
    login(none, "Alice")
    with none.websocket_connect("/ws") as alice:
        login(none, "Bob")
        with none.websocket_connect("/ws") as bob:
            for ws in (alice, bob):
                assert receive_until(ws, "hello")["device_id"] is None
            for _ in range(2):  # again after it was removed
                add = {"type": "device.add", "req": 1, "address": "206@demo", "name": "main"}
                alice.send_json(add)
                for ws in (alice, bob):  # on the same sockets
                    follow(ws, "main")
                    assert receive_until(ws, "snapshot")["state"]
                    while receive_until(ws, "device")["status"] != "online":
                        pass
                    assert receive_until(ws, "meters")
                wait_all_online(ctx)
                device = ctx.device
                write = {"type": "set", "req": 2, "path": "outputs.0.mute", "value": True}
                assert request(bob, write)["ok"]
                assert device.store.state.outputs[0].mute
                assert request(alice, {"type": "device.remove", "req": 3, "id": "main"})["ok"]
                for ws in (alice, bob):
                    follow(ws, None)
                assert device.session.status.value == "stopped"
                assert len(ctx.devices) == 0
                assert request(bob, {"type": "resync", "req": 4})["error"] == "no_device"
        with pytest.raises(LookupError):
            _ = ctx.device
