"""Mute all (issue #72): every input of every DSP, ahead of the queued writes; restoring turns
back on only what it turned off."""

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from tracks_dsp_controller.device import session as session_module
from tracks_dsp_controller.device.session import DeviceStatus, DeviceUnavailableError
from tracks_dsp_controller.protocol import commands as cmd
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE
from tracks_dsp_controller.server.app import create_app
from tracks_dsp_controller.server.devices import Device, build_devices
from tracks_dsp_controller.server.mute import MuteAll
from tracks_dsp_controller.server.settings import DspSpec, ServerConfig
from tracks_dsp_controller.state.registry import ParamError

from .test_multi_dsp import ctx_of, wait_all_online
from .test_server import login, receive_until, request

RECALL_U02 = bytes.fromhex("20 02")


# --- the server, from its clients -----------------------------------------------------------------
@pytest.fixture
def two(tmp_path: Path) -> Iterator[TestClient]:
    (tmp_path / "index.html").write_text("<!doctype html><title>UI</title>")
    config = ServerConfig(
        [DspSpec("main", "demo"), DspSpec("delay", "demo", model="206")],
        pin="4321",
        view_pin="999999",
        meter_rate_hz=10,
    )
    app = create_app(config, DEFAULT_PROFILE, web_dir=tmp_path)
    with TestClient(app) as client:
        wait_all_online(app.state.ctx)
        yield client


def mutes(device: Device) -> list[bool]:
    assert device.simulator is not None
    return [channel.mute for channel in device.simulator.device.live.inputs]


def next_mute_all(
    ws: WebSocketTestSession, until: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    """The next ``mute_all`` message that satisfies ``until`` (earlier ones are skipped)."""
    for _ in range(50):
        message = receive_until(ws, "mute_all")
        if until(message):
            return message
    raise AssertionError("no such mute_all message")


def statuses(message: dict[str, Any]) -> dict[str, str]:
    return {dsp["id"]: dsp["status"] for dsp in message.get("dsps", [])}


def test_mute_all_then_restore(two: TestClient) -> None:
    main, delay = list(ctx_of(two).devices)
    outputs = [output.mute for output in main.store.state.outputs]
    login(two, "Alice")
    with two.websocket_connect("/ws?device=main") as alice:
        login(two, "Bob")
        with two.websocket_connect("/ws?device=delay") as bob:
            assert receive_until(bob, "mute_all") == {"type": "mute_all", "active": False}
            mute_c = {"type": "set", "req": 1, "path": "inputs.2.mute", "value": True}
            assert request(alice, mute_c)["ok"]
            assert request(alice, {"type": "lock.acquire", "req": 2})["ok"]
            # Alice has control: Bob can mute everything all the same, on every DSP.
            assert request(bob, {"type": "mute_all", "req": 3})["ok"]
            told = next_mute_all(
                alice, lambda m: statuses(m) == {"main": "muted", "delay": "muted"}
            )
            assert told["by"] == "Bob"
            assert abs(told["at"] - time.time()) < 60
            assert all(mutes(main))
            assert all(mutes(delay))
            assert all(channel.mute for channel in main.store.state.inputs)
            assert [output.mute for output in main.store.state.outputs] == outputs
            # An action, not a mode: nothing is refused afterwards.
            gain = {"type": "set", "req": 4, "path": "outputs.0.gain_db", "value": -3}
            assert request(alice, gain)["ok"]
            # It brings the sound back: only who has control may.
            assert request(bob, {"type": "mute_all.restore", "req": 5})["error"] == "locked"
            assert request(alice, {"type": "mute_all.restore", "req": 6})["ok"]
            assert mutes(main) == [False, False, True, False]  # muted before: it stays muted
            assert not any(mutes(delay))
            next_mute_all(bob, lambda m: not m["active"])


def test_turning_every_input_back_on_by_hand_ends_it(two: TestClient) -> None:
    login(two)
    with two.websocket_connect("/ws?device=delay") as ws:
        count = len(ctx_of(two).devices.get("delay").store.state.inputs)  # type: ignore[union-attr]
        assert request(ws, {"type": "mute_all", "req": 1})["ok"]
        next_mute_all(ws, lambda m: statuses(m) == {"main": "muted", "delay": "muted"})
        for i in range(count):
            message = {"type": "set", "req": 2, "path": f"inputs.{i}.mute", "value": False}
            assert request(ws, message)["ok"]
            if i == 0:
                next_mute_all(ws, lambda m: statuses(m)["delay"] == "partly")
        next_mute_all(ws, lambda m: statuses(m) == {"main": "muted"})


def test_who_may_not_mute_everything(two: TestClient) -> None:
    main = ctx_of(two).devices.default
    assert main is not None
    login(two)
    with two.websocket_connect("/ws") as ws:
        # A locked screen is a device left alone: anyone could cut the sound from it.
        assert request(ws, {"type": "screen.lock", "req": 1})["ok"]
        assert request(ws, {"type": "mute_all", "req": 2})["error"] == "screen_locked"
    two.post("/api/login", json={"pin": "999999", "name": "Guest"})
    with two.websocket_connect("/ws") as guest:
        assert request(guest, {"type": "mute_all", "req": 1})["error"] == "read_only"
        assert request(guest, {"type": "mute_all.restore", "req": 2})["error"] == "read_only"
    assert not any(mutes(main))


def test_the_clients_see_an_offline_dsp_wait_for_its_mute(two: TestClient) -> None:
    delay = ctx_of(two).devices.get("delay")
    assert delay is not None
    assert delay.simulator is not None
    assert two.portal is not None
    delay.session.reconnect_min_s = delay.session.reconnect_max_s = 0.05
    delay.simulator.port = delay.simulator.bound_port  # restarts on the same port
    two.portal.call(delay.simulator.stop)
    login(two)
    with two.websocket_connect("/ws?device=main") as ws:
        while delay.session.status is not DeviceStatus.OFFLINE:
            time.sleep(0.01)
        assert request(ws, {"type": "mute_all", "req": 1})["ok"]
        next_mute_all(ws, lambda m: statuses(m) == {"main": "muted", "delay": "waiting"})
        two.portal.call(delay.simulator.start)
        next_mute_all(ws, lambda m: statuses(m) == {"main": "muted", "delay": "muted"})
        assert all(mutes(delay))


def test_a_removed_dsp_is_forgotten(two: TestClient) -> None:
    login(two)
    with two.websocket_connect("/ws?device=main") as ws:
        added = request(ws, {"type": "device.add", "req": 1, "address": "demo", "name": "extra"})
        assert added["ok"]
        wait_all_online(ctx_of(two))
        assert request(ws, {"type": "mute_all", "req": 2})["ok"]
        next_mute_all(ws, lambda m: statuses(m).get("extra") == "muted")
        assert request(ws, {"type": "device.remove", "req": 3, "id": "extra"})["ok"]
        next_mute_all(ws, lambda m: "extra" not in statuses(m))


# --- the hard cases, on one DSP -------------------------------------------------------------------
class Rig:
    """One simulated DSP and its Mute all."""

    def __init__(self, device: Device, mute_all: MuteAll) -> None:
        assert device.simulator is not None
        self.device, self.session, self.mute_all = device, device.session, mute_all
        self.sim = device.simulator

    @property
    def mutes(self) -> list[bool]:
        return mutes(self.device)

    @property
    def status(self) -> str | None:
        return statuses(self.mute_all.message()).get(self.device.id)

    async def until(self, condition: Callable[[], bool], timeout: float = 5.0) -> None:
        async with asyncio.timeout(timeout):
            while not condition():
                await asyncio.sleep(0.01)


@contextlib.asynccontextmanager
async def rig(**timing: float) -> AsyncIterator[Rig]:
    profile = DEFAULT_PROFILE.with_overrides({"timing": {"command_timeout_s": 0.2, **timing}})
    config = ServerConfig([DspSpec("dsp", "demo")])
    devices = build_devices(config, profile, lambda model: profile)
    device = devices.default
    assert device is not None
    assert device.simulator is not None
    device.simulator.device.timing.default_s = 0.0
    device.simulator.device.timing.recall_s = 0.2
    device.simulator.device.timing.store_s = 0.02
    device.session.reconnect_min_s = 0.05
    device.session.reconnect_max_s = 0.1
    mute_all = MuteAll(devices, lambda message: None)
    device.store.subscribe(lambda event: mute_all.on_store(device, event))
    device.session.on_status(lambda status, error: mute_all.on_status(device))
    await device.start()
    await device.session.wait_online(5)
    try:
        yield Rig(device, mute_all)
    finally:
        await mute_all.stop()
        await device.stop()


async def test_a_loaded_preset_is_not_restored_over() -> None:
    async with rig(active_slot_poll_s=0.05) as r:
        for recall in (
            lambda: r.session.recall(2, "c"),
            lambda: r.session.recall(r.session.store.state.active_slot, "c"),
        ):
            r.mute_all.trigger("c", "FOH")
            await r.until(lambda: r.status == "muted")
            await recall()
            assert not any(r.mutes)
            assert r.status is None
        # Recalled on the DSP's front panel.
        await r.session.recall(1, "c")
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.status == "muted")
        r.sim.device.handle(RECALL_U02)
        await r.until(lambda: r.status is None)
        assert not any(r.mutes)


async def test_the_mutes_of_a_loaded_preset_are_its_own() -> None:
    async with rig() as r:
        await r.session.write("inputs.2.mute", True, "c")
        await r.session.store_preset(5, "C muted", "c")
        await r.session.recall(1, "c")
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.status == "muted")
        await r.session.recall(5, "c")
        # Input C was on before the mute all, but this preset mutes it: nothing to restore.
        assert r.mutes == [False, False, True, False]
        assert r.status is None


async def test_storing_or_reading_the_dsp_again_keeps_it_to_restore() -> None:
    async with rig() as r:
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.status == "muted")
        await r.session.resync()
        await r.session.store_preset(5, "Muted", "c")
        await r.session.resync()
        assert r.status == "muted"
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)
        assert r.status is None


async def test_a_recall_under_way_does_not_bring_the_sound_back() -> None:
    async with rig() as r:
        recall = asyncio.create_task(r.session.recall(2, "c"))
        await asyncio.sleep(0.05)
        r.mute_all.trigger("c", "FOH")
        assert r.status == "muting"
        await recall
        await r.until(lambda: r.status == "muted")
        assert all(r.mutes)
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)


async def test_a_recall_between_two_of_the_mutes_does_not_either() -> None:
    async with rig() as r:
        recalls: list[asyncio.Task[None]] = []

        def recall_after_the_first(event: object) -> None:
            if not recalls:
                recalls.append(asyncio.create_task(r.session.recall(2, "c")))

        r.session.store.subscribe(recall_after_the_first)
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: bool(recalls) and recalls[0].done())
        await r.until(lambda: r.status == "muted")
        assert r.session.store.state.active_slot == 2
        assert all(r.mutes)
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)


@pytest.fixture
def asks_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each write first asks the DSP for its preset, and waits for the answer."""
    monkeypatch.setattr(session_module, "SLOT_FRESH_S", 0.0)
    monkeypatch.setattr(session_module, "SLOT_FRESH_ROUND_TRIPS", 0)


@pytest.mark.usefixtures("asks_first")
async def test_an_unmute_already_on_its_way_does_not_undo_it() -> None:
    async with rig(active_slot_poll_s=60) as r:
        await r.session.write("inputs.0.mute", True, "c")
        unmute = asyncio.create_task(r.session.write("inputs.0.mute", False, "c"))
        await asyncio.sleep(0)
        r.mute_all.trigger("d", "FOH")
        with pytest.raises(ParamError, match="meanwhile"):
            await unmute
        await r.until(lambda: r.status == "muted")
        assert all(r.mutes)


async def test_an_offline_dsp_is_muted_when_it_is_back() -> None:
    async with rig() as r:
        r.sim.port = r.sim.bound_port  # restarts on the same port
        await r.sim.stop()
        await r.until(lambda: r.session.status is DeviceStatus.OFFLINE)
        r.mute_all.trigger("c", "FOH")
        assert r.status == "waiting"
        await r.sim.start()
        await r.until(lambda: r.status == "muted")
        assert all(r.mutes)
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)


async def test_restoring_an_offline_dsp() -> None:
    async with rig() as r:
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.status == "muted")
        r.sim.port = r.sim.bound_port
        await r.sim.stop()
        await r.until(lambda: r.session.status is DeviceStatus.OFFLINE)
        # Its inputs cannot be turned on now: they stay to restore.
        with pytest.raises(DeviceUnavailableError):
            await r.mute_all.restore("c", "FOH")
        assert r.status == "muted"
        # Muted again, then restored before it came back: it is left alone.
        r.mute_all.trigger("c", "FOH")
        assert r.status == "waiting"
        with pytest.raises(DeviceUnavailableError):
            await r.mute_all.restore("c", "FOH")
        await r.sim.start()
        await r.session.wait_online(5)
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)
        assert r.status is None


async def test_a_mute_whose_answer_was_lost_is_restored_too() -> None:
    async with rig() as r:
        r.sim.faults.drop_rate = 1.0  # the DSP mutes the inputs, its answers are lost
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.session.status is DeviceStatus.OFFLINE)
        assert any(r.mutes)
        r.sim.faults.drop_rate = 0.0
        await r.until(lambda: r.status == "muted")
        assert all(r.mutes)
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)


async def test_linked_inputs_come_back_together() -> None:
    async with rig() as r:
        await r.session.set_links("inputs", [[0, 1]], "c")
        await r.session.write("inputs.3.mute", True, "c")
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.status == "muted")
        await r.mute_all.restore("c", "FOH")
        assert r.mutes == [False, False, False, True]


@pytest.mark.usefixtures("asks_first")
async def test_muting_again_while_restoring_wins() -> None:
    async with rig(active_slot_poll_s=60) as r:
        r.mute_all.trigger("c", "FOH")
        await r.until(lambda: r.status == "muted")
        r.sim.faults.extra_latency_s = 0.03  # each input takes a while
        restore = asyncio.create_task(r.mute_all.restore("c", "FOH"))
        await r.until(lambda: not all(r.mutes))
        r.mute_all.trigger("d", "Stage")
        with contextlib.suppress(ParamError):  # the unmute that was on its way
            await restore
        await r.until(lambda: r.status == "muted")
        await asyncio.sleep(0.2)  # nothing left on its way
        r.sim.faults.extra_latency_s = 0.0
        assert all(r.mutes)
        assert r.mute_all.message()["by"] == "Stage"
        await r.mute_all.restore("c", "FOH")
        assert not any(r.mutes)


async def test_the_mutes_go_ahead_of_the_waiting_writes() -> None:
    async with rig() as r:
        sent: list[cmd.Request] = []
        handle = r.sim.device.handle

        def spy(payload: bytes, *args: Any) -> Any:
            sent.append(cmd.decode_request(payload, DEFAULT_PROFILE))
            return handle(payload, *args)

        r.sim.device.handle = spy  # type: ignore[method-assign]
        faders = [
            asyncio.create_task(r.session.write(f"outputs.{i}.gain_db", -5.0, "c"))
            for i in range(8)
        ]
        await asyncio.sleep(0)
        r.mute_all.trigger("c", "FOH")
        await asyncio.gather(*faders)
        await r.until(lambda: r.status == "muted")
        writes = [type(q) for q in sent if isinstance(q, cmd.SetMute | cmd.SetGain)]
        assert writes.index(cmd.SetMute) <= 1  # at most the write in flight went first
        assert writes[writes.index(cmd.SetMute) :][:4] == [cmd.SetMute] * 4
