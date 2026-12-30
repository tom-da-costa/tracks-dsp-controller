"""The DSPs this server controls: one ``DeviceSession`` + ``StateStore`` each.

``DeviceManager`` keeps them in the order given on the command line, then those added by the
clients while it runs (in memory only: a restart forgets them). The first one is the default (a
client that names no device, or one that no longer exists, gets it); there is none while the
server has no DSP. Each DSP accepts a single TCP client (PROTOCOL.md §1), so there is one
connection per DSP, as with a single one.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from tracks_dsp_controller.device.session import DeviceSession
from tracks_dsp_controller.protocol.profile import MODELS, ProtocolProfile, detect_model
from tracks_dsp_controller.server.settings import DspSpec, ServerConfig
from tracks_dsp_controller.simulator import Faults, SimulatedDevice, SimulatorServer, apply_scenario
from tracks_dsp_controller.simulator.models import SIM_MODELS
from tracks_dsp_controller.state.counters import MeterCounters
from tracks_dsp_controller.state.store import StateStore

log = logging.getLogger(__name__)

type ModelProfile = Callable[[str], ProtocolProfile]
type DeviceFactory = Callable[[DspSpec], "Device"]

MAX_DEVICES = 16  # clients cannot add more


class DeviceExistsError(ValueError):
    """The server already controls a DSP at this address."""


class NameTakenError(ValueError):
    """Another DSP has this name."""


@dataclass(eq=False)
class Device:
    """One DSP: its connection, its state mirror and its counters."""

    spec: DspSpec
    session: DeviceSession
    store: StateStore
    counters: MeterCounters
    simulator: SimulatorServer | None = None
    removable: bool = False  # added by a client, which may remove it; not those of --dsp

    @property
    def id(self) -> str:
        return self.spec.name

    async def start(self) -> None:
        if self.simulator is not None:
            await self.simulator.start()
            # The simulator's port is only known once it runs.
            self.session.host = "127.0.0.1"
            self.session.port = self.simulator.bound_port
        await self.session.start()

    async def stop(self) -> None:
        await self.session.stop()
        if self.simulator is not None:
            await self.simulator.stop()


class DeviceManager:
    def __init__(self, devices: list[Device], factory: DeviceFactory) -> None:
        self._devices = {device.id: device for device in devices}
        self._factory = factory

    def __iter__(self) -> Iterator[Device]:
        # Over a copy: a DSP can be added or removed while a caller awaits in its loop.
        return iter(list(self._devices.values()))

    def __len__(self) -> int:
        return len(self._devices)

    @property
    def default(self) -> Device | None:
        return next(iter(self._devices.values()), None)

    def get(self, device_id: str | None) -> Device | None:
        return None if device_id is None else self._devices.get(device_id)

    def add(self, spec: DspSpec) -> Device:
        """Add a DSP, removable; the caller starts it."""
        if spec.name.lower() in {name.lower() for name in self._devices}:
            raise NameTakenError(f"a DSP is already named {spec.name}")
        # A DSP accepts one connection: a second one would only fight with the first.
        link = _link(spec)
        for device in self:
            if link is not None and _link(device.spec) == link:
                raise DeviceExistsError(f"{spec.target} is already here, as {device.id}")
        if len(self._devices) >= MAX_DEVICES:
            raise ValueError(f"at most {MAX_DEVICES} DSPs")
        device = self._factory(spec)
        device.removable = True
        self._devices[device.id] = device
        return device

    def discard(self, device: Device) -> None:
        """Forget a removable DSP; the caller stops it."""
        if not device.removable:
            raise ValueError(f"{device.id} was given at start (--dsp): it cannot be removed")
        self._devices.pop(device.id, None)

    async def start(self) -> None:
        for device in self:
            await device.start()

    async def stop(self) -> None:
        # Concurrently: each one closes its own TCP connection.
        await asyncio.gather(*(device.stop() for device in self))

    async def resync_loop(self, interval: float) -> None:
        while True:
            await asyncio.sleep(interval)
            for device in self:
                with contextlib.suppress(Exception):
                    await device.session.resync()


def _link(spec: DspSpec) -> tuple[str, int] | None:
    """What two DSPs cannot share: the address, or the USB port (``usb`` is ``usb:1``)."""
    if spec.demo:
        return None  # each one has its own simulator
    host = spec.host.lower()
    return ("usb:1" if host == "usb" else host, 0 if spec.usb else spec.port)


def build_devices(
    config: ServerConfig,
    profile: ProtocolProfile,
    model_profile: ModelProfile,
    *,
    simulated_device: SimulatedDevice | None = None,
) -> DeviceManager:
    """A ``Device`` per DSP of the configuration; each ``demo`` one gets its own simulator, in
    this process (``simulated_device``, for the tests, replaces the first one's)."""

    def build(spec: DspSpec, given: SimulatedDevice | None = None) -> Device:
        # The profile until the device is identified: its --model, or the base one.
        start = profile
        if spec.model in MODELS and detect_model(profile.model) != spec.model:
            start = model_profile(spec.model)
        simulator = None
        if spec.demo:
            # The simulated model: the DSP's, or the profile's (408 by default) with auto.
            key = spec.model if spec.model in MODELS else detect_model(start.model) or "408"
            sim_profile = start if key == detect_model(start.model) else model_profile(key)
            device = given or SimulatedDevice(sim_profile, model=SIM_MODELS[key])
            faults = Faults()
            if given is None:
                apply_scenario(config.demo_scenario, device, faults)
            simulator = SimulatorServer(
                device, host="127.0.0.1", port=0, faults=faults, device_id=spec.device_id
            )
        store = StateStore()
        # A simulator's port is only known once it runs (Device.start).
        session = DeviceSession(
            "127.0.0.1" if spec.demo else spec.host,
            spec.port,
            start,
            store,
            meter_rate_hz=config.meter_rate_hz,
            model=spec.model,
            profile_for=model_profile,
            device_id=spec.device_id,
            device_code=spec.code,
        )
        counters = MeterCounters(start.input_count, start.output_count)
        return Device(spec, session, store, counters, simulator)

    devices = []
    given = simulated_device
    for spec in config.dsps:
        devices.append(build(spec, given if spec.demo else None))
        if spec.demo:
            given = None
    return DeviceManager(devices, build)
