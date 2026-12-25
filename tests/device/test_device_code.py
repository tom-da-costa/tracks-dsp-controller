"""Device session and a DSP locked with a code (PROTOCOL.md §5.1), over TCP."""

import asyncio
from collections.abc import AsyncIterator

import pytest

from tracks_dsp_controller.device import session as session_module
from tracks_dsp_controller.device.session import (
    DeviceSession,
    DeviceStatus,
    NotLockedError,
)
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE
from tracks_dsp_controller.simulator import Faults, SimulatedDevice, SimulatorServer, apply_scenario
from tracks_dsp_controller.state.store import StateStore

P = DEFAULT_PROFILE.with_overrides({"timing": {"command_timeout_s": 0.2}})


@pytest.fixture(autouse=True)
def no_wrong_code_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_module, "WRONG_CODE_DELAY_S", 0.0)


@pytest.fixture
async def sim() -> AsyncIterator[SimulatorServer]:
    device = SimulatedDevice(P, device_code="A1BA")
    device.timing.default_s = 0.0
    apply_scenario("demo", device, Faults())
    async with SimulatorServer(device, port=0) as server:
        yield server


def make_session(sim: SimulatorServer, code: str | None = None) -> DeviceSession:
    return DeviceSession(
        "127.0.0.1",
        sim.bound_port,
        P,
        StateStore(),
        reconnect_min_s=0.05,
        reconnect_max_s=0.2,
        device_code=code,
    )


async def wait_status(session: DeviceSession, status: DeviceStatus, timeout: float = 5) -> None:
    async with asyncio.timeout(timeout):
        while session.status is not status:
            await asyncio.sleep(0.01)


async def test_known_code_unlocks_at_each_connection(sim: SimulatorServer) -> None:
    session = make_session(sim, "a1ba")
    await session.start()
    try:
        await session.wait_online(5)
        assert session.store.state.preset_name == "Demo 3-way"
        # a reconnection gives the code again
        sim.kick()
        await wait_status(session, DeviceStatus.OFFLINE)
        await session.wait_online(5)
    finally:
        await session.stop()


async def test_without_the_code_the_session_waits_for_it(sim: SimulatorServer) -> None:
    session = make_session(sim)
    await session.start()
    try:
        await wait_status(session, DeviceStatus.LOCKED)
        assert session.last_error == "the DSP is locked with a code"
        assert session.store.state.preset_name == ""  # nothing read
        # the connection is closed, and it does not retry on its own: the DSP stays free
        handled = sim.device.requests_handled
        await asyncio.sleep(0.3)
        assert sim.client_count == 0
        assert sim.device.requests_handled == handled
        assert session.status is DeviceStatus.LOCKED
        with pytest.raises(ValueError, match="4 characters"):
            await session.unlock("12")
        assert await session.unlock("0000") is False
        assert session.status is DeviceStatus.LOCKED
        assert session.last_error == "wrong DSP code"
        assert await session.unlock("a1ba") is True
        await session.wait_online(5)
        assert session.store.state.preset_name == "Demo 3-way"
        with pytest.raises(NotLockedError):
            await session.unlock("A1BA")
        # the accepted code is kept for the reconnections
        sim.kick()
        await wait_status(session, DeviceStatus.OFFLINE)
        await session.wait_online(5)
    finally:
        await session.stop()


async def test_a_refused_code_from_the_configuration_is_dropped(sim: SimulatorServer) -> None:
    session = make_session(sim, "9999")
    await session.start()
    try:
        await wait_status(session, DeviceStatus.LOCKED)
        assert session.last_error == "wrong DSP code"
        assert await session.unlock("A1BA") is True
        await session.wait_online(5)
    finally:
        await session.stop()


async def test_stop_ends_a_pending_unlock(sim: SimulatorServer) -> None:
    session = make_session(sim)
    await session.start()
    await wait_status(session, DeviceStatus.LOCKED)
    sim.faults.drop_rate = 1.0  # the DSP stops answering: the attempt hangs on timeouts
    attempt = asyncio.create_task(session.unlock("A1BA"))
    await asyncio.sleep(0.05)
    await session.stop()
    with pytest.raises(session_module.DeviceUnavailableError):
        await attempt
