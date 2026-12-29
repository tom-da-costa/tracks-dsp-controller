"""Backup and restore of the stored presets, against the simulator over TCP."""

import asyncio
import io
import zipfile
from collections.abc import AsyncIterator
from dataclasses import replace

import pytest

from tests.device.test_session import EDITOR_FILE, P, make_device, until
from tracks_dsp_controller.device.session import (
    DeviceSession,
    DeviceStatus,
    PresetBusyError,
    PresetExport,
    PresetMemoryError,
    RestoreInterruptedError,
)
from tracks_dsp_controller.protocol import backup_file as bf
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol import preset_file as pf
from tracks_dsp_controller.protocol import responses as rsp
from tracks_dsp_controller.protocol.commands import Opcode
from tracks_dsp_controller.protocol.profile import load_profile
from tracks_dsp_controller.simulator import SimulatedDevice, SimulatorServer
from tracks_dsp_controller.simulator.device import Link, Reply
from tracks_dsp_controller.simulator.models import SIM_MODELS
from tracks_dsp_controller.state.registry import ParamError
from tracks_dsp_controller.state.store import StateStore

END = pf.stored_end(cm.LAYOUT_408)


def editor_config() -> cm.RawConfig:
    return cm.decode_config(pf.decode_preset_file(EDITOR_FILE.read_bytes(), "408", cm.LAYOUT_408))


@pytest.fixture
async def sim() -> AsyncIterator[SimulatorServer]:
    device = make_device()
    device.timing.page_write_s = 0.0
    device.set_preset(20, editor_config())
    async with SimulatorServer(device, port=0) as server:
        yield server


@pytest.fixture
async def session(sim: SimulatorServer) -> AsyncIterator[DeviceSession]:
    s = DeviceSession("127.0.0.1", sim.bound_port, P, StateStore(), reconnect_min_s=0.05)
    await s.start()
    await s.wait_online(5)
    yield s
    await s.stop()


class Tap:
    """See (and change) what the simulated DSP answers."""

    def __init__(self, device: SimulatedDevice) -> None:
        self.opcodes: list[int] = []
        self.seen: list[bytes] = []
        self._handle = device.handle
        self.lose: set[int] = set()  # memory reads or page writes left unanswered, by rank
        self.rank = 0
        device.handle = self.handle  # type: ignore[method-assign]

    def handle(self, payload: bytes, link: Link | None = None) -> Reply:
        self.seen.append(payload)
        reply = self._handle(payload, link)
        if payload[0] in (Opcode.READ_MEMORY, Opcode.WRITE_PRESET_PAGE):
            self.rank += 1
            if self.rank in self.lose:
                return Reply(None)
        return reply

    def sent(self, opcode: Opcode) -> int:
        return sum(payload[0] == opcode for payload in self.seen)


def stored(device: SimulatedDevice) -> list[bytes]:
    return [cm.encode_config(preset)[2:END] for preset in device.presets]


def wipe(device: SimulatedDevice) -> None:
    for slot in range(1, 21):
        device.presets[slot] = device.presets[0]


async def test_backup_holds_every_stored_preset(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    tap = Tap(sim.device)
    live, active = sim.device.config_blob, sim.device.active_slot
    progress: list[tuple[int, int]] = []
    result = await session.backup_presets(lambda done, total: progress.append((done, total)))
    assert result.filename.startswith("DSP408 presets 20")
    assert result.filename.endswith(".zip")
    assert result.notes == ()
    assert progress == [(n, 20) for n in range(1, 21)]
    files = bf.decode_backup(result.data, 20)
    kept = [s for s in range(1, 21) if sim.device.presets[s] is not sim.device.presets[0]]
    assert list(files) == kept
    assert kept[-1] == 20
    assert files[20] == EDITOR_FILE.read_bytes()  # byte for byte what the editor exports
    for slot, file in files.items():
        blob = pf.decode_preset_file(file, "408", cm.LAYOUT_408)
        assert blob[2:END] == cm.encode_config(sim.device.presets[slot])[2:END]
    # The sound did not change, and nothing was recalled or written.
    assert (sim.device.config_blob, sim.device.active_slot) == (live, active)
    allowed = {Opcode.READ_MEMORY, Opcode.PRESET_NAME, Opcode.METERS, Opcode.ACTIVE_PRESET}
    assert {payload[0] for payload in tap.seen} <= allowed
    reads = [p for p in tap.seen if p[0] == Opcode.READ_MEMORY]
    assert all(p[3] <= 50 and int.from_bytes(p[1:3], "little") >= 0x17 for p in reads)


async def test_restore_after_losing_everything(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    before = stored(sim.device)
    data = (await session.backup_presets()).data
    live = sim.device.config_blob
    wipe(sim.device)
    await session.resync()
    assert {p.name for p in session.store.state.presets} == {"Default Preset"}
    checked = session.check_backup(data)
    assert all(preset.error is None and preset.notes == () for preset in checked)
    assert await session.restore_presets(data, [p.slot for p in checked], "a") == ()
    assert stored(sim.device) == before
    assert sim.device.config_blob == live
    state = session.store.state
    assert state.presets[19].name == sim.device.presets[20].preset_name
    assert (state.active_slot, state.preset_name) == (1, "Demo 4-way")


async def test_restore_some_presets_only(session: DeviceSession, sim: SimulatorServer) -> None:
    data = (await session.backup_presets()).data
    wipe(sim.device)
    await session.restore_presets(data, [20], "a")
    changed = [s for s in range(1, 21) if sim.device.presets[s] is not sim.device.presets[0]]
    assert changed == [20]


async def test_restore_the_active_preset_updates_the_unsaved_changes(
    session: DeviceSession,
) -> None:
    data = (await session.backup_presets()).data
    await session.recall(1, "a")
    await session.write("outputs.0.gain_db", -7.0, "a")
    await session.store_preset(1, "Changed", "a")
    assert session.store.state.modified is False
    await session.restore_presets(data, [1], "a")
    # The live setup is still the one with the changes: it now differs from U01.
    assert session.store.state.modified is True
    assert session.store.state.presets[0].name == "Demo 4-way"
    found = session.unsaved_changes()
    assert found is not None
    assert [change.path for change in found] == ["outputs.0.gain_db"]
    await session.recall(1, "a")
    await session.restore_presets(data, [1], "a")
    assert session.store.state.modified is False


async def test_everything_else_goes_on_meanwhile(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    sim.device.timing.default_s = 0.002
    meters = 0

    def count(reading: object) -> None:
        nonlocal meters
        meters += reading is not None

    session.on_meters(count)
    backup = asyncio.create_task(session.backup_presets())
    await asyncio.sleep(0.05)
    muted: list[int] = []
    async with asyncio.timeout(0.5):
        await session.write("outputs.1.gain_db", -3.0, "b")
        await session.mute_inputs("b", muted.append)
    assert set(muted) == {0, 1, 2, 3}
    with pytest.raises(PresetBusyError):
        await session.backup_presets()
    assert not backup.done()
    # A preset stored meanwhile is either wholly in the backup or not at all.
    await session.store_preset(18, "Meanwhile", "b")
    files = bf.decode_backup((await backup).data, 20)
    blob = pf.decode_preset_file(files[18], "408", cm.LAYOUT_408)
    assert blob[2:END] == cm.encode_config(sim.device.presets[18])[2:END]
    assert meters >= 3


async def test_a_store_during_the_read_of_its_slot(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    """Half of the record read before the store, half after: it is read again."""
    tap, inner = Tap(sim.device), sim.device.handle
    other = replace(editor_config(), preset_name="Mono Sub")  # the name alone would not tell

    def handle(payload: bytes, link: Link | None = None) -> Reply:
        reply = inner(payload, link)
        if tap.rank == 29 + 10 and payload[0] == Opcode.READ_MEMORY:
            sim.device.presets[2] = other
            session._stores += 1
        return reply

    sim.device.handle = handle  # type: ignore[method-assign]
    files = bf.decode_backup((await session.backup_presets()).data, 20)
    blob = pf.decode_preset_file(files[2], "408", cm.LAYOUT_408)
    assert blob[2:END] == cm.encode_config(other)[2:END]


async def test_lost_answers_do_not_spoil_a_backup(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    expected = (await session.backup_presets()).data
    Tap(sim.device).lose = {5, 40}
    again = (await session.backup_presets()).data
    assert bf.decode_backup(again, 20) == bf.decode_backup(expected, 20)


async def test_an_unknown_memory_layout_is_refused(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    inner = sim.device.handle

    def shifted(payload: bytes, link: Link | None = None) -> Reply:
        reply = inner(payload, link)
        if isinstance(reply.response, rsp.MemoryData):
            data = reply.response.data
            return Reply(rsp.MemoryData(b"\xff\xff" + data[:-2]))
        return reply

    sim.device.handle = shifted  # type: ignore[method-assign]
    with pytest.raises(PresetMemoryError, match="U01"):
        await session.backup_presets()
    assert session.status is DeviceStatus.ONLINE


async def test_factory_slots(session: DeviceSession, sim: SimulatorServer) -> None:
    inner = sim.device.handle

    def renamed(payload: bytes, link: Link | None = None) -> Reply:
        if payload == bytes((Opcode.PRESET_NAME, 9)):
            return Reply(rsp.PresetName(9, "Mine"))
        return inner(payload, link)

    sim.device.handle = renamed  # type: ignore[method-assign]
    result = await session.backup_presets()
    assert result.notes == ("U10 'Mine' holds the factory settings: left out",)
    wipe(sim.device)
    sim.device.handle = inner  # type: ignore[method-assign]
    with pytest.raises(ParamError, match="no preset"):
        await session.backup_presets()


async def test_lost_connection_during_a_restore(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    data = (await session.backup_presets()).data
    before = stored(sim.device)
    wipe(sim.device)
    inner, tap = sim.device.handle, Tap(sim.device)

    def handle(payload: bytes, link: Link | None = None) -> Reply:
        if tap.sent(Opcode.WRITE_PRESET_PAGE) == 40 and payload[0] == Opcode.WRITE_PRESET_PAGE:
            sim.device.handle = inner  # type: ignore[method-assign]
            return Reply(None, crash=True)
        return tap.handle(payload, link)

    sim.device.handle = handle  # type: ignore[method-assign]
    with pytest.raises(RestoreInterruptedError) as failed:
        await session.restore_presets(data, [1, 2, 20], "a")
    assert failed.value.slot == 2
    assert stored(sim.device)[1] == before[1]
    await until(lambda: session.status is not DeviceStatus.ONLINE)
    await session.wait_online(5)
    # The same file again puts everything right.
    await session.restore_presets(data, [1, 2, 20], "a")
    assert [stored(sim.device)[s] for s in (1, 2, 20)] == [before[s] for s in (1, 2, 20)]


async def test_a_restore_that_does_not_hold_is_reported(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    data = (await session.backup_presets()).data
    inner = sim.device.handle

    def forgetful(payload: bytes, link: Link | None = None) -> Reply:
        if payload[0] == Opcode.WRITE_PRESET_PAGE and payload[1] > 0:
            return Reply(rsp.PresetPageWritten(payload[1]))  # acknowledged, not written
        return inner(payload, link)

    wipe(sim.device)
    sim.device.handle = forgetful  # type: ignore[method-assign]
    with pytest.raises(RestoreInterruptedError, match="U20 does not hold what was written"):
        await session.restore_presets(data, [20], "a")
    assert session.status is DeviceStatus.ONLINE


async def test_a_preset_being_restored_is_neither_recalled_nor_stored(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    data = (await session.backup_presets()).data
    sim.device.timing.page_write_s = 0.01
    restore = asyncio.create_task(session.restore_presets(data, [2], "a"))
    await until(lambda: session._restoring == 2)
    with pytest.raises(PresetBusyError):
        await session.recall(2, "b")
    with pytest.raises(PresetBusyError):
        await session.store_preset(2, "x", "b")
    await session.recall(1, "b")
    await restore
    assert session.status is DeviceStatus.ONLINE
    await session.recall(2, "b")


async def test_restore_checks_the_file_before_sending(
    session: DeviceSession, sim: SimulatorServer
) -> None:
    good = editor_config()
    accents = replace(
        good, preset_name="Été", inputs=(replace(good.inputs[0], name="Médi"), *good.inputs[1:])
    )
    loud = replace(good, outputs=(replace(good.outputs[0], gain=999), *good.outputs[1:]))

    def prs(config: cm.RawConfig, identity: str = "DSP408 V0104P") -> bytes:
        return pf.encode_preset_file(cm.encode_config(config), cm.LAYOUT_408, identity)

    data = bf.encode_backup(
        [
            (3, "accents", prs(accents)),
            (4, "loud", prs(loud)),
            (5, "206", prs(good, "DSP206 V0104P")),
        ],
        (2026, 12, 29, 0, 0, 0),
    )
    three, four, five = session.check_backup(data)
    assert (three.name, three.error) == ("Ete", None)
    assert four.error is not None
    assert "gain=999" in four.error
    assert five.error is not None
    assert "DSP 206" in five.error
    tap = Tap(sim.device)
    for slots in ([], [6], [3, 4], [5]):
        with pytest.raises(ParamError):
            await session.restore_presets(data, slots, "a")
    with pytest.raises(ParamError):
        session.check_backup(b"not a zip")
    assert tap.sent(Opcode.WRITE_PRESET_PAGE) == 0
    notes = await session.restore_presets(data, [3], "a")
    assert notes == ("U03: name 'Été' written as 'Ete'", "U03: In A: name 'Médi' written as 'Medi'")
    assert sim.device.presets[3].preset_name == "Ete"
    assert sim.device.presets[3].inputs[0].name == "Medi"


@pytest.mark.parametrize("model", ["206", "204"])
async def test_other_models(model: str) -> None:
    profile = load_profile(model=model)
    device = SimulatedDevice(profile, model=SIM_MODELS[model])
    device.timing.default_s = device.timing.page_write_s = 0.0
    layout = cm.layout_for(profile)
    device.set_preset(7, cm.default_config("Seven", layout))
    async with SimulatorServer(device, port=0) as server:
        s = DeviceSession("127.0.0.1", server.bound_port, profile, StateStore())
        await s.start()
        try:
            await s.wait_online(5)
            if model == "204":  # its memory is not known: nothing is asked
                with pytest.raises(PresetMemoryError):
                    await s.backup_presets()
                with pytest.raises(PresetMemoryError):
                    s.check_backup(b"")
                return
            result: PresetExport = await s.backup_presets()
            with zipfile.ZipFile(io.BytesIO(result.data)) as archive:
                assert archive.namelist() == ["U07 Seven.prs"]
            device.presets[7] = device.presets[0]
            await s.restore_presets(result.data, [7], "a")
            assert device.presets[7].preset_name == "Seven"
        finally:
            await s.stop()
