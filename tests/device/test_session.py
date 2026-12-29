"""Device session against the simulator over TCP."""

import asyncio
import contextlib
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from tracks_dsp_controller.device import session as session_module
from tracks_dsp_controller.device.session import (
    DeviceSession,
    DeviceStatus,
    DeviceUnavailableError,
    ImportInterruptedError,
    PresetChangedError,
    PresetImport,
    clamp_meter_rate,
)
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol import preset_file as pf
from tracks_dsp_controller.protocol.meters import MeterReading
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE
from tracks_dsp_controller.simulator import Faults, SimulatedDevice, SimulatorServer, apply_scenario
from tracks_dsp_controller.state.registry import ParamError
from tracks_dsp_controller.state.store import Patch, Snapshot, StateStore

P = DEFAULT_PROFILE.with_overrides({"timing": {"command_timeout_s": 0.2}})


def make_device() -> SimulatedDevice:
    device = SimulatedDevice(P)
    device.timing.default_s = 0.0
    device.timing.recall_s = 0.02
    device.timing.store_s = 0.02
    apply_scenario("demo", device, Faults())
    return device


@pytest.fixture
async def sim() -> AsyncIterator[SimulatorServer]:
    async with SimulatorServer(make_device(), port=0) as server:
        yield server


@pytest.fixture
async def session(sim: SimulatorServer) -> AsyncIterator[DeviceSession]:
    s = DeviceSession(
        "127.0.0.1",
        sim.bound_port,
        P,
        StateStore(),
        meter_rate_hz=10,
        reconnect_min_s=0.05,
        reconnect_max_s=0.2,
    )
    await s.start()
    await s.wait_online(5)
    yield s
    await s.stop()


async def test_connects_and_mirrors_state(session: DeviceSession) -> None:
    state = session.store.state
    assert session.status is DeviceStatus.ONLINE
    assert session.info.model == "DSP408"
    assert state.preset_name == "Demo 4-way"
    assert state.active_slot == 1
    assert state.presets[1].name == "Mono Sub"
    assert state.outputs[0].name == "Sub"
    assert session.store.rev == 1


async def test_write_updates_device_and_store_after_ack(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    events: list[Snapshot | Patch] = []
    session.store.subscribe(events.append)
    write = await session.write("outputs.0.gain_db", -6.04, "client-a")
    assert write.changes == (("outputs.0.gain_db", -6.0),)
    assert session.store.state.outputs[0].gain_db == -6.0
    assert sim.device.live.outputs[0].gain == 220
    assert isinstance(events[-1], Patch)
    assert events[-1].origin == "client-a"


async def test_concurrent_fader_writes_converge(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    await asyncio.gather(
        *(session.write("outputs.1.gain_db", -float(i) / 10, f"c{i % 3}") for i in range(100))
    )
    assert session.store.state.outputs[1].gain_db == -9.9
    assert sim.device.live.outputs[1].gain == 181


async def test_invalid_write_is_rejected_before_sending(session: DeviceSession) -> None:
    with pytest.raises(ParamError):
        await session.write("outputs.0.gain_db", "x", "c")


async def test_meters_arrive(session: DeviceSession) -> None:
    readings: list[MeterReading | None] = []
    session.on_meters(readings.append)
    await asyncio.sleep(0.35)
    assert len(readings) >= 2
    reading = readings[-1]
    assert reading is not None
    assert len(reading.levels_db) == 12


async def test_meter_rate_is_clamped(session: DeviceSession) -> None:
    session.meter_rate_hz = 50
    assert session.meter_rate_hz == 10
    session.meter_rate_hz = 0.1
    assert session.meter_rate_hz == 1
    assert clamp_meter_rate(5) == 5


async def test_recall_rereads_state(session: DeviceSession) -> None:
    events: list[Snapshot | Patch] = []
    session.store.subscribe(events.append)
    await session.recall(2, "client-b")
    assert session.store.state.preset_name == "Mono Sub"
    assert session.store.state.active_slot == 2
    assert isinstance(events[-1], Snapshot)
    with pytest.raises(ParamError):
        await session.recall(21, "x")


async def test_store_preset(session: DeviceSession, sim: SimulatorServer) -> None:
    await session.write("outputs.2.mute", True, "c")
    await session.store_preset(5, "Gig 2026", "client-c")
    state = session.store.state
    assert state.presets[4].name == "Gig 2026"
    assert state.active_slot == 5
    assert sim.device.presets[5].preset_name == "Gig 2026"
    assert sim.device.presets[5].outputs[2].mute
    for bad_slot, bad_name in [(0, "x"), (21, "x"), (1, "fifteen chars!!"), (1, "café")]:
        with pytest.raises(ParamError):
            await session.store_preset(bad_slot, bad_name, "c")


async def test_resync_picks_up_front_panel_changes(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    sim.device.handle(bytes.fromhex("35 07 01"))  # someone mutes Out4 on the device
    assert not session.store.state.outputs[3].mute
    await session.resync()
    assert session.store.state.outputs[3].mute


async def test_reconnects_after_disconnect(session: DeviceSession, sim: SimulatorServer) -> None:
    statuses: list[DeviceStatus] = []
    session.on_status(lambda status, error: statuses.append(status))
    went_offline = asyncio.Event()
    session.on_status(
        lambda status, error: went_offline.set() if status is DeviceStatus.OFFLINE else None
    )
    sim.faults.disconnect_after = 1
    await asyncio.wait_for(went_offline.wait(), 5)
    sim.faults.disconnect_after = None
    await session.wait_online(5)
    assert DeviceStatus.OFFLINE in statuses
    assert statuses[-1] is DeviceStatus.ONLINE
    await session.write("outputs.0.mute", True, "c")


async def test_offline_operations_raise(sim: SimulatorServer) -> None:
    s = DeviceSession("127.0.0.1", 1, P, StateStore(), reconnect_min_s=0.05)
    with pytest.raises(DeviceUnavailableError):
        await s.write("outputs.0.mute", True, "c")
    await s.start()
    await asyncio.sleep(0.1)
    assert s.status in (DeviceStatus.OFFLINE, DeviceStatus.CONNECTING)
    assert s.last_error is None or s.last_error
    with pytest.raises(DeviceUnavailableError):
        await s.recall(1, "c")
    with pytest.raises(DeviceUnavailableError):
        await s.resync()
    await s.stop()
    assert s.status is DeviceStatus.STOPPED


async def test_survives_a_stressed_link() -> None:
    device = make_device()
    faults = Faults(drop_rate=0.05, corrupt_rate=0.02, nan_meter_rate=0.1, seed=1)
    async with SimulatorServer(device, port=0, faults=faults) as server:
        s = DeviceSession("127.0.0.1", server.bound_port, P, StateStore(), reconnect_min_s=0.05)
        await s.start()
        await s.wait_online(10)
        ok = 0
        for i in range(30):
            try:
                await s.write("outputs.0.gain_db", -float(i), "c")
                ok += 1
            except (TimeoutError, DeviceUnavailableError, ConnectionError):
                await s.wait_online(10)
        assert ok >= 20
        await s.stop()


# Every channel-detail parameter, as (path, value) pairs.
DETAIL_WRITES: list[tuple[str, Any]] = [
    ("inputs.1.phase", True),
    ("inputs.1.peq_bypass", True),
    ("inputs.1.peq.3", {"gain_db": -4.5, "freq_hz": 250.0, "q": 2.0, "type": 1}),
    ("inputs.1.peq.7", {"bypass": True}),
    ("inputs.1.crossover.hpf", {"freq_hz": 40.0, "slope": 5, "enabled": True}),
    ("inputs.1.gate", {"threshold_db": -60.0, "attack_ms": 5, "hold_ms": 50, "release_ms": 200}),
    ("inputs.1.geq.0", -6.0),
    ("inputs.1.geq.30", 3.5),
    ("inputs.1.name", "Vox"),
    ("outputs.4.phase", True),
    ("outputs.4.delay_ms", 12.5),
    ("outputs.4.peq.8", {"gain_db": 6.0, "freq_hz": 8000.0, "q": 0.7, "type": 2}),
    ("outputs.4.crossover.hpf", {"freq_hz": 120.0, "slope": 10, "enabled": True}),
    ("outputs.4.crossover.lpf", {"freq_hz": 3000.0, "slope": 8, "enabled": True}),
    ("outputs.4.crossover.lpf", {"enabled": False}),
    ("outputs.4.compressor", {"ratio": 6, "knee_db": 3, "attack_ms": 20, "threshold_db": -12}),
    ("outputs.4.limiter", {"attack_ms": 2, "release_ms": 100, "threshold_db": -3}),
    ("outputs.4.name", "Mid L"),
]


async def test_detail_parameters_round_trip_through_the_device(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    for path, value in DETAIL_WRITES:
        await session.write(path, value, "c")
    before = session.store.state.model_dump()
    state = session.store.state
    assert state.inputs[1].peq[3].type == 1
    assert state.inputs[1].peq[3].gain_db == -4.5
    assert state.outputs[4].crossover.lpf == state.outputs[4].crossover.lpf.model_copy(
        update={"enabled": False, "slope": 8}
    )
    assert state.outputs[4].delay_ms == pytest.approx(12.5, abs=0.011)
    assert state.outputs[4].compressor.ratio == 6
    assert state.inputs[1].name == "Vox"
    # Re-read everything from the device: the simulator's config blob must give the same state.
    await session.resync()
    assert session.store.state.model_dump() == before


async def test_concurrent_partial_writes_to_one_band_keep_every_field(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    # Two clients edit different fields of the same band before the first write is acked.
    await asyncio.gather(
        session.write("outputs.3.peq.2", {"gain_db": -3.0}, "a"),
        session.write("outputs.3.peq.2", {"freq_hz": 500.0}, "b"),
        session.write("outputs.3.peq.2", {"type": 1}, "a"),
    )
    band = session.store.state.outputs[3].peq[2]
    assert band.gain_db == -3.0
    assert band.freq_hz == pytest.approx(500, rel=0.02)
    assert band.type == 1
    await session.resync()
    assert session.store.state.outputs[3].peq[2] == band


# --- unstable link ---------------------------------------------------------------------------
# Short slow-command timeout, so that a lost recall answer is noticed quickly.
FAST = P.with_overrides({"timing": {"slow_command_timeout_s": 0.3}})


@pytest.fixture
async def flaky() -> AsyncIterator[tuple[DeviceSession, SimulatorServer]]:
    async with SimulatorServer(make_device(), port=0) as server:
        s = DeviceSession(
            "127.0.0.1",
            server.bound_port,
            FAST,
            StateStore(),
            meter_rate_hz=10,
            reconnect_min_s=0.05,
            reconnect_max_s=0.2,
        )
        await s.start()
        await s.wait_online(5)
        yield s, server
        await s.stop()


def went(session: DeviceSession, status: DeviceStatus) -> asyncio.Event:
    event = asyncio.Event()
    session.on_status(lambda s, error: event.set() if s is status else None)
    return event


async def test_stays_online_on_a_slow_link(
    flaky: tuple[DeviceSession, SimulatorServer],
) -> None:
    session, sim = flaky
    offline = went(session, DeviceStatus.OFFLINE)
    sim.faults.extra_latency_s = 0.5  # above the 0.2 s floor: the timeout must adapt
    ok = 0
    for i in range(6):
        try:
            await session.write("outputs.0.gain_db", -float(i), "c")
            ok += 1
        except TimeoutError:
            pass
    assert ok >= 4
    assert not offline.is_set()
    assert session.store.state.outputs[0].gain_db == -5.0
    assert sim.device.live.outputs[0].gain == 230


async def test_a_dead_link_is_detected(flaky: tuple[DeviceSession, SimulatorServer]) -> None:
    session, sim = flaky
    offline = went(session, DeviceStatus.OFFLINE)
    sim.faults.drop_rate = 1.0  # the TCP connection stays up, nothing comes back
    await asyncio.wait_for(offline.wait(), 4)
    assert "no answer" in (session.last_error or "") or "timed out" in (session.last_error or "")
    sim.faults.drop_rate = 0.0
    await session.wait_online(5)


async def test_an_unanswered_write_is_reread(
    flaky: tuple[DeviceSession, SimulatorServer],
) -> None:
    session, sim = flaky
    sim.faults.drop_rate = 1.0  # the DSP applies the write, the ACK is lost
    with pytest.raises(TimeoutError):
        await session.write("outputs.1.mute", True, "c")
    sim.faults.drop_rate = 0.0
    assert sim.device.live.outputs[1].mute
    for _ in range(50):  # re-read in the background
        if session.store.state.outputs[1].mute:
            break
        await asyncio.sleep(0.05)
    assert session.store.state.outputs[1].mute


async def test_a_recall_that_fails_half_way_rereads_everything(
    flaky: tuple[DeviceSession, SimulatorServer],
) -> None:
    session, sim = flaky
    offline = went(session, DeviceStatus.OFFLINE)
    sim.faults.drop_rate = 1.0  # the DSP recalls the preset, its answer is lost
    with pytest.raises(DeviceUnavailableError, match="recall"):
        await session.recall(2, "c")
    await asyncio.wait_for(offline.wait(), 2)  # the state is unknown: reconnect and re-read
    sim.faults.drop_rate = 0.0
    await session.wait_online(5)
    assert sim.device.active_slot == 2
    assert session.store.state.active_slot == 2
    assert session.store.state.preset_name == "Mono Sub"


async def test_stop_right_after_a_failed_recall_ends(
    flaky: tuple[DeviceSession, SimulatorServer],
) -> None:
    # The stop cancels the session while it tears the dropped connection down: that cancel must
    # not be swallowed (the reconnection loop would then run forever).
    session, sim = flaky
    sim.faults.drop_rate = 1.0
    with pytest.raises(DeviceUnavailableError):
        await session.recall(2, "c")
    await asyncio.wait_for(session.stop(), 2)
    assert session.status is DeviceStatus.STOPPED


EDITOR_FILE = Path(__file__).parent.parent / "fixtures" / "presets" / "dsp408_editor.prs"


async def test_import_preset_file(session: DeviceSession, sim: SimulatorServer) -> None:
    data = EDITOR_FILE.read_bytes()
    result = await session.import_preset(data, "client-a")
    assert result == PresetImport("FSMXLmGDLsEq", ())
    file_blob = pf.decode_preset_file(data, "408", cm.LAYOUT_408)
    differing = {name for *_, name in cm.diff_blobs(file_blob, sim.device.config_blob)}
    assert differing <= {"marker", "preset_name"}
    state = session.store.state
    assert state.modified is True
    assert [ch.name for ch in state.outputs] == ["Sub", "Kick", "Med", "High"] * 2
    assert state.outputs[0].linked == [4]
    assert state.inputs[2].mute
    assert state.inputs[2].linked == [3]


async def test_import_and_store(session: DeviceSession, sim: SimulatorServer) -> None:
    result = await session.import_preset(EDITOR_FILE.read_bytes(), "a", slot=5, name="Imported")
    assert result.name == "Imported"
    assert sim.device.presets[5].preset_name == "Imported"
    assert sim.device.presets[5].outputs[3].delay == 506
    state = session.store.state
    assert (state.active_slot, state.modified, state.presets[4].name) == (5, False, "Imported")


async def test_import_refuses_bad_files_before_sending(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    before = sim.device.config_blob
    data = EDITOR_FILE.read_bytes()
    for bad, kwargs in [
        (data[:100], {}),
        (data.replace(b"DSP408", b"DSP206", 1), {}),
        (data, {"slot": 0}),
        (data, {"slot": 3, "name": "fifteen chars!!"}),
    ]:
        with pytest.raises(ParamError):
            await session.import_preset(bad, "a", **kwargs)
    assert sim.device.config_blob == before


async def test_export_preset_file(session: DeviceSession, sim: SimulatorServer) -> None:
    exported = await session.export_preset()
    assert exported.filename == "Demo 4-way.prs"
    assert len(exported.data) == 1452
    assert exported.data.startswith(b"***DSP408V010***")
    blob = pf.decode_preset_file(exported.data, "408", cm.LAYOUT_408)
    end = pf.stored_end(cm.LAYOUT_408)
    assert blob[2:end] == sim.device.config_blob[2:end]
    # A file exported and loaded back changes nothing.
    assert (await session.import_preset(exported.data, "a")).notes == ()
    assert sim.device.config_blob[2:end] == blob[2:end]


async def until(condition: Callable[[], bool], timeout: float = 5.0) -> None:
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.01)


@contextlib.asynccontextmanager
async def connected(
    device: SimulatedDevice, **timing: float
) -> AsyncIterator[tuple[DeviceSession, SimulatorServer]]:
    """A session on ``device``, with profile timings of its own."""
    async with SimulatorServer(device, port=0) as server:
        s = DeviceSession(
            "127.0.0.1",
            server.bound_port,
            P.with_overrides({"timing": timing}),
            StateStore(),
            meter_rate_hz=10,
            reconnect_min_s=0.05,
            reconnect_max_s=0.2,
        )
        await s.start()
        await s.wait_online(5)
        yield s, server
        await s.stop()


# --- a preset recalled on the DSP's front panel ----------------------------------------------
RECALL_U02 = bytes.fromhex("20 02")


async def test_a_front_panel_recall_is_noticed() -> None:
    async with connected(make_device(), active_slot_poll_s=0.05) as (session, sim):
        assert session.store.state.active_slot == 1
        sim.device.handle(RECALL_U02)
        await until(lambda: session.store.state.active_slot == 2)
        state = session.store.state
        assert state.preset_name == "Mono Sub"
        assert state.modified is None  # nobody saw the recall: what changed since is unknown
        assert session.unsaved_changes() is None


async def test_a_write_never_brings_the_old_preset_back(monkeypatch: pytest.MonkeyPatch) -> None:
    # The active preset is asked for so rarely here that only the check before a write can help.
    monkeypatch.setattr(session_module, "SLOT_FRESH_S", 0.0)
    monkeypatch.setattr(session_module, "SLOT_FRESH_ROUND_TRIPS", 0)
    async with connected(make_device(), active_slot_poll_s=60) as (session, sim):
        await session.write("outputs.0.limiter", {"threshold_db": -12.0}, "c")
        await session.store_preset(2, "Other", "c")
        await session.recall(1, "c")
        assert session.store.state.outputs[0].limiter.threshold_db != -12.0
        sim.device.handle(RECALL_U02)
        limiter = sim.device.live.outputs[0].limiter
        # Merged with the old preset's threshold, this one would lift the limiter.
        with pytest.raises(PresetChangedError):
            await session.write("outputs.0.limiter", {"release_ms": 200.0}, "c")
        assert sim.device.live.outputs[0].limiter == limiter
        await until(lambda: session.store.state.active_slot == 2)
        await session.write("outputs.0.limiter", {"release_ms": 200.0}, "c")
        assert session.store.state.outputs[0].limiter.threshold_db == -12.0
        assert sim.device.live.outputs[0].limiter == replace(limiter, release=199)


async def test_a_store_never_saves_another_preset_over_the_one_shown() -> None:
    async with connected(make_device(), active_slot_poll_s=60) as (session, sim):
        before = sim.device.presets[1]
        sim.device.handle(RECALL_U02)  # just before "Save in U01"
        with pytest.raises(PresetChangedError):
            await session.store_preset(1, "Demo 4-way", "c")
        with pytest.raises(PresetChangedError):
            await session.set_links("outputs", [[0, 1]], "c")
        assert sim.device.presets[1] == before
        assert session.status is DeviceStatus.ONLINE
        await until(lambda: session.store.state.active_slot == 2)


async def test_the_front_panel_can_be_left_alone() -> None:
    asked: list[bytes] = []
    async with connected(make_device(), active_slot_poll_s=0) as (session, server):
        handle = server.device.handle

        def spy(payload: bytes, *args: Any) -> Any:
            asked.append(payload)
            return handle(payload, *args)

        server.device.handle = spy  # type: ignore[method-assign]
        await session.write("outputs.0.mute", True, "c")
        await asyncio.sleep(0.2)
        assert asked
        assert bytes.fromhex("14") not in asked


# --- unexpected values ------------------------------------------------------------------------
def with_gate_attack(config: cm.RawConfig, raw: int) -> cm.RawConfig:
    first = config.inputs[0]
    gate = replace(first.gate, attack=raw)
    return replace(config, inputs=(replace(first, gate=gate), *config.inputs[1:]))


async def test_a_dsp_holding_an_odd_value_can_be_controlled() -> None:
    device = make_device()
    device.live = with_gate_attack(device.live, 1500)  # the editor stops at 999 ms
    async with connected(device) as (session, _):
        assert session.store.state.inputs[0].gate.attack_ms == 999.0
        await session.write("outputs.0.mute", True, "c")


async def test_an_unexpected_error_does_not_end_the_session(
    sim: SimulatorServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_state = session_module.build_state
    failures = 2

    def broken(*args: Any, **kwargs: Any) -> Any:
        nonlocal failures
        if failures:
            failures -= 1
            raise KeyError("nobody foresaw this")
        return build_state(*args, **kwargs)

    monkeypatch.setattr(session_module, "build_state", broken)
    seen: list[tuple[DeviceStatus, str | None]] = []
    s = DeviceSession("127.0.0.1", sim.bound_port, P, StateStore(), reconnect_min_s=0.02)
    s.on_status(lambda status, error: seen.append((status, error)))
    await s.start()
    await s.wait_online(5)
    assert (DeviceStatus.OFFLINE, "unexpected error: 'nobody foresaw this'") in seen
    # The same during a sequence: reported to its client, then everything is read again.
    failures = 1
    with pytest.raises(DeviceUnavailableError, match="nobody foresaw"):
        await s.recall(2, "c")
    await until(lambda: s.status is DeviceStatus.OFFLINE)
    await s.wait_online(5)
    assert s.store.state.active_slot == 2
    await s.stop()


async def test_a_damaged_preset_file_is_refused_before_sending(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    before = sim.device.config_blob
    blob = pf.decode_preset_file(EDITOR_FILE.read_bytes(), "408", cm.LAYOUT_408)
    damaged = cm.encode_config(with_gate_attack(cm.decode_config(blob), 1500))
    data = pf.encode_preset_file(damaged, cm.LAYOUT_408, "DSP408 V0104P")
    with pytest.raises(ParamError, match="attack=1500"):
        await session.import_preset(data, "a")
    assert sim.device.config_blob == before
    assert session.status is DeviceStatus.ONLINE
    assert session.interrupted_import is None


# --- exports of read-only sessions ------------------------------------------------------------
async def test_paced_exports_share_one_config_read(
    session: DeviceSession, sim: SimulatorServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(session_module, "PACED_READ_INTERVAL_S", 0.6)
    reads: list[float] = []
    handle = sim.device.handle

    def spy(payload: bytes, *args: Any) -> Any:
        if payload == bytes.fromhex("27 00"):  # the first page of a config read
            reads.append(asyncio.get_running_loop().time())
        return handle(payload, *args)

    monkeypatch.setattr(sim.device, "handle", spy)
    await session.write("outputs.0.gain_db", -3.0, "foh")
    exports = await asyncio.gather(*(session.export_preset(paced=True) for _ in range(50)))
    assert len(reads) == 1
    assert len({e.data for e in exports}) == 1
    blob = pf.decode_preset_file(exports[0].data, "408", cm.LAYOUT_408)
    assert cm.decode_config(blob).outputs[0].gain == 250
    # Nothing changed since: that read still tells the truth.
    await session.export_preset(paced=True)
    assert len(reads) == 1
    # Something did: it is read again, but not before the interval is over.
    await session.write("outputs.0.gain_db", -4.0, "foh")
    again = await session.export_preset(paced=True)
    assert len(reads) == 2
    assert reads[1] - reads[0] >= 0.5
    blob = pf.decode_preset_file(again.data, "408", cm.LAYOUT_408)
    assert cm.decode_config(blob).outputs[0].gain == 240
    # A full session never waits.
    await session.export_preset()
    await session.export_preset()
    assert len(reads) == 4


# --- an import that stops half-way --------------------------------------------------------------
def cut_import_after(sim: SimulatorServer, writes: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """Drop the connection after ``writes`` parameter writes, then let the DSP be reached."""
    handle = sim.device.handle
    left = writes

    def cut(payload: bytes, *args: Any) -> Any:
        nonlocal left
        reply = handle(payload, *args)
        if payload[0] >= 0x2A and payload[0] not in (0x2C, 0x40):
            left -= 1
            if left == 0:
                sim.faults.disconnect_after = 1
        if payload[0] == 0x10:
            sim.faults.disconnect_after = None
        return reply

    monkeypatch.setattr(sim.device, "handle", cut)


@pytest.fixture
def cut_import(
    session: DeviceSession, sim: SimulatorServer, monkeypatch: pytest.MonkeyPatch
) -> Callable[[int], Any]:
    async def run(writes: int) -> None:
        """Start an import, lose the DSP after ``writes`` writes and come back online."""
        cut_import_after(sim, writes, monkeypatch)
        offline = went(session, DeviceStatus.OFFLINE)
        with pytest.raises(ImportInterruptedError):
            await session.import_preset(EDITOR_FILE.read_bytes(), "a")
        await asyncio.wait_for(offline.wait(), 2)
        await session.wait_online(5)

    return run


async def test_an_interrupted_import_can_be_undone(
    session: DeviceSession, sim: SimulatorServer, cut_import: Callable[[int], Any]
) -> None:
    await session.write("outputs.2.gain_db", -7.0, "c")
    before = sim.device.config_blob
    state = session.store.state.model_copy(deep=True)
    changes = session.unsaved_changes()
    told: list[str | None] = []
    session.on_status(lambda status, error: told.append(session.interrupted_import))
    await cut_import(30)
    assert all(out.mute for out in sim.device.live.outputs)
    assert session.interrupted_import == "FSMXLmGDLsEq"
    assert told[-1] == "FSMXLmGDLsEq"  # with the status "online": the clients can offer it
    assert await session.undo_import("a") == ()
    end = pf.stored_end(cm.LAYOUT_408)
    assert sim.device.config_blob[2:end] == before[2:end]
    assert session.store.state == state
    assert session.unsaved_changes() == changes
    assert session.interrupted_import is None
    assert told[-1] is None
    with pytest.raises(ParamError):
        await session.undo_import("a")


async def test_an_undo_that_fails_can_be_tried_again(
    session: DeviceSession,
    sim: SimulatorServer,
    cut_import: Callable[[int], Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = sim.device.config_blob
    await cut_import(30)
    cut_import_after(sim, 5, monkeypatch)
    offline = went(session, DeviceStatus.OFFLINE)
    with pytest.raises(DeviceUnavailableError):
        await session.undo_import("a")
    await asyncio.wait_for(offline.wait(), 2)
    await session.wait_online(5)
    assert session.interrupted_import == "FSMXLmGDLsEq"
    # Loading another file instead, cut as well: the setup to go back to is still the first one.
    await cut_import(12)
    await session.undo_import("a")
    end = pf.stored_end(cm.LAYOUT_408)
    assert sim.device.config_blob[2:end] == before[2:end]


async def test_an_interrupted_import_is_forgotten_when_pointless(
    session: DeviceSession, sim: SimulatorServer, cut_import: Callable[[int], Any]
) -> None:
    await cut_import(10)
    assert session.interrupted_import
    session.keep_import()  # "leave it like this"
    assert session.interrupted_import is None
    await cut_import(10)
    assert session.interrupted_import
    await session.recall(1, "a")  # a whole preset, mutes included
    assert session.interrupted_import is None
    await cut_import(10)
    sim.device.handle(RECALL_U02)  # the same on the front panel
    await until(lambda: session.interrupted_import is None)
    assert session.store.state.active_slot == 2


async def test_an_import_cut_at_its_very_start_leaves_its_mutes_to_undo(
    session: DeviceSession, sim: SimulatorServer, cut_import: Callable[[int], Any]
) -> None:
    assert not all(out.mute for out in sim.device.live.outputs)
    await cut_import(3)  # nothing but mutes so far
    assert session.interrupted_import
    await session.undo_import("a")
    assert [o.mute for o in session.store.state.outputs] == [
        o.mute for o in sim.device.presets[1].outputs
    ]


async def test_an_import_that_only_missed_its_check_is_not_interrupted(
    session: DeviceSession, sim: SimulatorServer, cut_import: Callable[[int], Any]
) -> None:
    current = cm.decode_config(sim.device.config_blob)
    blob = pf.decode_preset_file(EDITOR_FILE.read_bytes(), "408", cm.LAYOUT_408)
    plan = pf.plan_import(current, cm.decode_config(blob), P)
    writes = sum(r.OPCODE >= 0x2A for r in plan.requests)
    await cut_import(writes)  # every write went through, the config read afterwards did not
    assert session.interrupted_import is None
    assert session.store.state.outputs[0].name == "Sub"
    assert not all(out.mute for out in session.store.state.outputs)
