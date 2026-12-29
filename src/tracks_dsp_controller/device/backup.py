"""Read and write the presets stored in the DSP, without recalling them (PROTOCOL.md §7.2).

Like ``reader``, shared by the device session and the probe tool: ``send`` is whatever takes one
request to the DSP and returns its answer.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from tracks_dsp_controller.device.reader import UnexpectedResponseError, expect
from tracks_dsp_controller.protocol import commands as cmd
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol import preset_memory as pm
from tracks_dsp_controller.protocol import responses as rsp
from tracks_dsp_controller.protocol.backup_file import slot_label
from tracks_dsp_controller.protocol.preset_file import preset_name
from tracks_dsp_controller.protocol.profile import ProtocolProfile

type Send = Callable[[cmd.Request], Awaitable[rsp.Response]]


async def _read_blob(send: Send, profile: ProtocolProfile, slot: int) -> bytes | None:
    record = b""
    for request in pm.record_reads(profile, slot):
        data = expect(await send(request), rsp.MemoryData).data
        if len(data) != request.length:
            raise UnexpectedResponseError(f"asked for {request.length} bytes, got {len(data)}")
        record += data
        if not pm.is_stored(record):
            return None
    return pm.blob_of_record(record, cm.layout_for(profile))


async def read_preset(send: Send, profile: ProtocolProfile, slot: int) -> tuple[str, bytes | None]:
    """Name and config blob of user preset ``slot`` (blob None: factory content).

    The name is asked with the documented request too: ``PresetMemoryError`` if it is not the
    record's, the sign that the memory of this firmware is laid out in another way."""
    blob = await _read_blob(send, profile, slot)
    name = expect(await send(cmd.GetPresetName(slot - 1)), rsp.PresetName).name
    if blob is not None and preset_name(blob) != name:
        raise pm.PresetMemoryError(
            f"{slot_label(slot)} is named {name!r}, but its record {preset_name(blob)!r}"
        )
    return name, blob


async def write_preset(send: Send, profile: ProtocolProfile, slot: int, blob: bytes) -> None:
    """Store ``blob`` as user preset ``slot``, the live setup untouched, then check it."""
    for request in pm.record_pages(blob, profile, slot):
        reply = expect(await send(request), rsp.PresetPageWritten)
        if reply.page != request.page:
            raise UnexpectedResponseError(f"wrote page {request.page}, got page {reply.page}")
    stored = await _read_blob(send, profile, slot)
    if stored is None or not pm.same_record(stored, blob, cm.layout_for(profile)):
        raise UnexpectedResponseError(f"{slot_label(slot)} does not hold what was written")
