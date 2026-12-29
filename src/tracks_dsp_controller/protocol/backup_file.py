"""Backup of the presets stored in a DSP: a ZIP of preset files (.prs), one per user preset.

Each file is named after its slot, ``U01 Name.prs``, and opens in the official editor as well. The
slots left at their factory content are not in it. No I/O here: bytes in, bytes out.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Iterable

from tracks_dsp_controller.protocol.preset_file import PresetFileError, file_name

FILE_SUFFIX = ".zip"
MAX_ENTRIES = 100
ENTRY_MAX_BYTES = 16 * 1024  # a DSP 408 preset file is 1452 bytes
_ENTRY = re.compile(r"(?:.*/)?U(\d\d)(?:\D.*)?\.prs", re.IGNORECASE | re.DOTALL)

type ZipDate = tuple[int, int, int, int, int, int]


def slot_label(slot: int) -> str:
    return f"U{slot:02d}"


def encode_backup(presets: Iterable[tuple[int, str, bytes]], date: ZipDate) -> bytes:
    """ZIP of ``(slot, name, preset file)`` entries."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for slot, name, data in presets:
            info = zipfile.ZipInfo(f"{slot_label(slot)} {file_name(name)}", date)
            info.external_attr = 0o644 << 16
            archive.writestr(info, data, zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def decode_backup(data: bytes, preset_count: int) -> dict[int, bytes]:
    """Preset files of a backup by slot, in slot order. Other files in the ZIP are ignored."""
    found: dict[int, bytes] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ENTRIES:
                raise PresetFileError("too many files for a backup of presets")
            for info in entries:
                match = _ENTRY.fullmatch(info.filename)
                if match is None:
                    continue
                slot = int(match[1])
                if not 1 <= slot <= preset_count:
                    raise PresetFileError(f"{info.filename!r}: this DSP has no such preset")
                if slot in found:
                    raise PresetFileError(f"two files for {slot_label(slot)}")
                with archive.open(info) as entry:
                    content = entry.read(ENTRY_MAX_BYTES + 1)  # whatever size the ZIP claims
                if len(content) > ENTRY_MAX_BYTES:
                    raise PresetFileError(f"{info.filename!r} is too large for a preset file")
                found[slot] = content
    except PresetFileError:
        raise
    except Exception as exc:  # zipfile raises about anything on a damaged or encrypted file
        raise PresetFileError(f"not a backup of presets (.zip), or a damaged one: {exc}") from exc
    if not found:
        raise PresetFileError("no preset (U01 … .prs) in this file")
    return dict(sorted(found.items()))
