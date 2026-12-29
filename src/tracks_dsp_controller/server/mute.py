"""Mute all: one gesture mutes every input of every DSP (issue #72).

It is an action, not a mode: nothing is refused afterwards. The server remembers which inputs it
turned off, so that "restore" turns only those back on. A DSP that is offline, or does not
answer, is muted as soon as it can be.

The record of a DSP ends when nothing is left to restore on it: its inputs were turned back on
(here or one by one), or another preset was loaded, which decides since then.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from tracks_dsp_controller.aio import cancel_and_wait
from tracks_dsp_controller.device.pipeline import CommandTimeoutError, PipelineClosedError
from tracks_dsp_controller.device.session import DeviceStatus, DeviceUnavailableError
from tracks_dsp_controller.server.devices import Device, DeviceManager
from tracks_dsp_controller.state.store import Snapshot, StoreEvent

log = logging.getLogger(__name__)

_INPUT_MUTE = re.compile(r"inputs\.(\d+)\.mute")


@dataclass
class _DspMute:
    done: bool = False  # every input was muted (else: being done, or waiting for the DSP)
    inputs: set[int] = field(default_factory=set)  # those it turned off, still muted
    task: asyncio.Task[None] | None = None


class MuteAll:
    def __init__(
        self, devices: DeviceManager, on_change: Callable[[dict[str, Any]], object]
    ) -> None:
        self.devices = devices
        self.on_change = on_change  # gets the message for the clients
        self._entries: dict[str, _DspMute] = {}
        self._by_id = ""
        self._by_name = ""
        self._at = 0.0
        self._count = 0  # how many times it was triggered
        self._told: dict[str, Any] = self.message()

    # --- what the clients are told --------------------------------------------------------------
    def message(self) -> dict[str, Any]:
        if not self._entries:
            return {"type": "mute_all", "active": False}
        return {
            "type": "mute_all",
            "active": True,
            "by": self._by_name,
            "at": self._at,
            "dsps": [
                {"id": device.id, "status": self._status(device, entry)}
                for device in self.devices
                if (entry := self._entries.get(device.id)) is not None
            ],
        }

    @staticmethod
    def _status(device: Device, entry: _DspMute) -> str:
        if not entry.done:
            online = device.session.status is DeviceStatus.ONLINE
            return "muting" if online else "waiting"
        return "muted" if all(ch.mute for ch in device.store.state.inputs) else "partly"

    def _changed(self) -> None:
        message = self.message()
        if message != self._told:
            self._told = message
            self.on_change(message)

    # --- requests -------------------------------------------------------------------------------
    def trigger(self, client_id: str, name: str) -> None:
        """Mute every input of every DSP; the clients are told how far it went."""
        log.warning("every input muted by %s", name)
        self._by_id, self._by_name, self._at = client_id, name, time.time()
        self._count += 1
        for device in self.devices:
            # Again: what the first one turned off is still to restore.
            self._entries.setdefault(device.id, _DspMute()).done = False
            self._start(device)
        self._changed()

    async def restore(self, origin: str, name: str) -> None:
        """Turn back on the inputs it turned off; what could not be done stays to restore."""
        log.info("inputs muted by the mute all turned back on by %s", name)
        results = await asyncio.gather(
            *(
                self._restore(device, entry, origin)
                for device in self.devices
                if (entry := self._entries.get(device.id)) is not None
            ),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result

    async def _restore(self, device: Device, entry: _DspMute, origin: str) -> None:
        count = self._count
        if entry.task is not None:
            await asyncio.wait([entry.task])  # its writes are queued: let them go first
        try:
            for index in sorted(entry.inputs):
                if self._count != count:
                    return  # everything was muted again meanwhile
                if index in entry.inputs:  # else a linked input brought it back
                    await device.session.write(f"inputs.{index}.mute", False, origin)
        finally:
            if self._count == count:
                entry.done = True  # an offline DSP is no longer to be muted when it is back
            self._settle(device)
            self._changed()

    # --- on each DSP ----------------------------------------------------------------------------
    def _start(self, device: Device) -> None:
        entry = self._entries.get(device.id)
        if entry is None or entry.done or device.session.status is not DeviceStatus.ONLINE:
            return
        if entry.task is None or entry.task.done():
            entry.task = asyncio.create_task(self._mute(device, entry), name=f"mute-{device.id}")

    async def _mute(self, device: Device, entry: _DspMute) -> None:
        try:
            while True:
                try:
                    await device.session.mute_inputs(self._by_id, entry.inputs.add)
                except CommandTimeoutError:
                    # Until the DSP answers, or the pipeline gives up on it.
                    log.warning("mute all: %s did not answer, trying again", device.id)
                    continue
                # A recall can slip in between two of the writes, and undo the first ones.
                if all(channel.mute for channel in device.store.state.inputs):
                    break
        except (DeviceUnavailableError, PipelineClosedError):
            log.warning("mute all: %s is lost, it will be muted when it is back", device.id)
            return
        entry.done = True
        self._settle(device)
        self._changed()

    def _settle(self, device: Device) -> None:
        entry = self._entries.get(device.id)
        if entry is not None and entry.done and not entry.inputs:
            del self._entries[device.id]

    # --- what happens to the DSPs -----------------------------------------------------------------
    def on_status(self, device: Device) -> None:
        self._start(device)
        self._changed()

    def on_store(self, device: Device, event: StoreEvent) -> None:
        entry = self._entries.get(device.id)
        if entry is None:
            return
        if isinstance(event, Snapshot):
            if event.preset_loaded:
                entry.inputs.clear()  # the mutes are the preset's now
            # In place: a mute under way adds to it.
            inputs = device.store.state.inputs
            entry.inputs &= {i for i, channel in enumerate(inputs) if channel.mute}
        else:
            for path, value in event.changes:
                if value is False and (found := _INPUT_MUTE.fullmatch(path)):
                    entry.inputs.discard(int(found[1]))
        self._settle(device)
        self._changed()

    async def forget(self, device: Device) -> None:
        """The DSP was removed."""
        entry = self._entries.pop(device.id, None)
        if entry is not None:
            if entry.task is not None:
                await cancel_and_wait(entry.task)
            self._changed()

    async def stop(self) -> None:
        for entry in list(self._entries.values()):
            if entry.task is not None:
                await cancel_and_wait(entry.task)
