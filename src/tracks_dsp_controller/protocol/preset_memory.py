"""The presets stored in the DSP, read and written without recalling them (PROTOCOL.md §7.2).

The settings memory holds one record per user preset. A record starts like the config blob (§7),
marker included, and stops after the per-band PEQ bypass masks: it keeps the same settings as a
preset file (.prs). Measured by t.racks-studio (MIT) on the V0104P firmware in an emulator, not
yet verified on a real DSP.
"""

from __future__ import annotations

from tracks_dsp_controller.protocol import commands as cmd
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.preset_file import NAME_START, stored_end
from tracks_dsp_controller.protocol.profile import ProtocolProfile

FACTORY_NAME = "Default Preset"  # name of a slot that was never stored
_USER, _FACTORY = 0xFF, 0x00  # first byte of a record


class PresetMemoryError(ValueError):
    """The memory does not hold presets where they are expected."""


def record_reads(profile: ProtocolProfile, slot: int) -> tuple[cmd.ReadMemory, ...]:
    """Requests that read the useful part of user preset ``slot`` (1 = U01)."""
    start = profile.preset_base + (slot - 1) * profile.preset_record_size
    end = start + stored_end(cm.layout_for(profile))
    size = profile.memory_read_size
    return tuple(cmd.ReadMemory(a, min(size, end - a)) for a in range(start, end, size))


def is_stored(record: bytes) -> bool:
    """Whether a record holds a user preset (False: the factory content)."""
    if record[:1] not in (bytes((_USER,)), bytes((_FACTORY,))):
        raise PresetMemoryError(f"no preset record there (it starts with {record[:2].hex(' ')})")
    return record[0] == _USER


def blob_of_record(record: bytes, layout: cm.ConfigLayout) -> bytes:
    """Config blob of a record. What it does not keep (whole-PEQ bypass, unknown trailer bytes)
    is 0, as in ``decode_preset_file``."""
    end = stored_end(layout)
    if len(record) < end:
        raise PresetMemoryError(f"record of {len(record)} bytes, expected {end}")
    marker = cm.MARKER_MODIFIED.to_bytes(NAME_START, "big")
    return marker + record[NAME_START:end] + bytes(layout.size - end)


def record_pages(
    blob: bytes, profile: ProtocolProfile, slot: int
) -> tuple[cmd.WritePresetPage, ...]:
    """Requests that store ``blob`` as user preset ``slot`` (1 = U01)."""
    size = profile.page_size
    padded = blob.ljust(profile.page_count * size, b"\x00")
    return tuple(
        cmd.WritePresetPage(page, slot - 1, padded[page * size : (page + 1) * size])
        for page in range(profile.page_count)
    )


def same_record(a: bytes, b: bytes, layout: cm.ConfigLayout) -> bool:
    """Whether two config blobs make the same stored preset."""
    end = stored_end(layout)
    return a[NAME_START:end] == b[NAME_START:end]
