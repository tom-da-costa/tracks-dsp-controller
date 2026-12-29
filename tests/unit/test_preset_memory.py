"""Stored presets: memory map, records, backup file."""

import contextlib
import io
import itertools
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from tracks_dsp_controller.protocol import backup_file as bf
from tracks_dsp_controller.protocol import commands as cmd
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol import preset_file as pf
from tracks_dsp_controller.protocol import preset_memory as pm
from tracks_dsp_controller.protocol import responses as rsp
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE as P
from tracks_dsp_controller.protocol.profile import ProfileError, load_profile

FIXTURES = Path(__file__).parents[1] / "fixtures"
EDITOR_FILE = FIXTURES / "presets" / "dsp408_editor.prs"
DATE = (2026, 12, 29, 12, 0, 0)


def editor_config() -> cm.RawConfig:
    blob = pf.decode_preset_file(EDITOR_FILE.read_bytes(), "408", cm.LAYOUT_408)
    return cm.decode_config(blob)


def test_requests_on_the_wire() -> None:
    assert cmd.ReadMemory(0x17, 50).encode(P) == bytes.fromhex("19 17 00 32")
    page = cmd.WritePresetPage(28, 19, bytes(50))
    assert page.encode(P) == bytes.fromhex("25 1c 13") + bytes(50)
    for request in (cmd.ReadMemory(0x5BD, 50), page):
        assert cmd.decode_request(request.encode(P), P) == request
    for reply in (rsp.MemoryData(b"\x01\x02"), rsp.PresetPageWritten(28)):
        assert rsp.decode_response(reply.encode()) == reply
    with pytest.raises(rsp.ResponseError):
        rsp.decode_response(b"\x25")


@pytest.mark.parametrize(
    "request_",
    [
        cmd.ReadMemory(0x16, 1),  # the system settings: passwords
        cmd.ReadMemory(0x00, 50),
        cmd.ReadMemory(0x17, 251),  # hangs the DSP
        cmd.ReadMemory(0x17, 0),
        cmd.ReadMemory(0x17 + 21 * 1450 - 49, 50),  # past the last record
        cmd.WritePresetPage(29, 0, bytes(50)),
        cmd.WritePresetPage(0, 20, bytes(50)),
        cmd.WritePresetPage(0, 0, bytes(49)),
    ],
)
def test_dangerous_requests_are_refused(request_: cmd.Request) -> None:
    with pytest.raises(cmd.CommandError):
        request_.encode(P)


def test_memory_of_each_model() -> None:
    assert load_profile(model="206").preset_record_size == 950
    unknown = load_profile(model="204")
    assert not unknown.has_preset_memory
    with pytest.raises(cmd.CommandError, match="not known"):
        cmd.ReadMemory(0x17, 50).encode(unknown)
    for wrong in ({"preset_base": 0x16}, {"memory_read_size": 251}, {"preset_record_size": 1448}):
        with pytest.raises(ProfileError):
            P.with_overrides({"memory": wrong})


def test_record_reads_cover_the_kept_settings_only() -> None:
    reads = pm.record_reads(P, 2)
    assert reads[0].address == 0x17 + 1450
    assert all(a.address + a.length == b.address for a, b in itertools.pairwise(reads))
    assert sum(r.length for r in reads) == 1436
    assert max(r.length for r in pm.record_reads(P, 20)) == 50
    for read in pm.record_reads(P, 20):
        read.encode(P)


def test_record_to_blob_and_pages() -> None:
    blob = editor_config().image
    record = blob[:1436] + b"\xff" * 14
    assert pm.is_stored(record)
    assert pm.blob_of_record(record, cm.LAYOUT_408) == blob
    pages = pm.record_pages(blob, P, 3)
    assert [(p.page, p.index) for p in pages] == [(n, 2) for n in range(29)]
    assert b"".join(p.data for p in pages) == blob + bytes(2)
    assert not pm.is_stored(b"\x00\xff")
    with pytest.raises(pm.PresetMemoryError):
        pm.is_stored(b"\x12\x34")
    with pytest.raises(pm.PresetMemoryError):
        pm.blob_of_record(record[:1000], cm.LAYOUT_408)


@pytest.mark.parametrize("path", sorted((FIXTURES / "config").glob("dsp408*.bin")), ids=str)
def test_real_configs_can_be_restored(path: Path) -> None:
    """The checks before a restore accept what a real DSP 408 held."""
    pf.check_config(cm.decode_config(path.read_bytes()), P)


def test_check_config_refuses_values_out_of_range() -> None:
    config = editor_config()
    pf.check_config(config, P)
    out, first_in = config.outputs[0], config.inputs[0]
    for bad in (
        replace(config, outputs=(replace(out, gain=401), *config.outputs[1:])),
        replace(config, outputs=(replace(out, link=0x100), *config.outputs[1:])),
        replace(config, outputs=(replace(out, crosspoints=(401, 0, 0, 0)), *config.outputs[1:])),
        replace(config, inputs=(replace(first_in, delay=0xFFFF), *config.inputs[1:])),
    ):
        with pytest.raises(pf.PresetFileError):
            pf.check_config(bad, P)


# --- backup file ---------------------------------------------------------------------------------
def zipped(*files: tuple[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files:
            archive.writestr(name, data)
    return buffer.getvalue()


def test_backup_file_round_trip() -> None:
    data = bf.encode_backup([(1, "Live A/B", b"one"), (20, "Été", b"two")], DATE)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.namelist() == ["U01 Live A_B.prs", "U20 Été.prs"]
    assert bf.decode_backup(data, 20) == {1: b"one", 20: b"two"}


def test_backup_file_zipped_again_by_hand() -> None:
    data = zipped(
        ("backup/U03 b.prs", b"3"),
        ("backup/u01.prs", b"1"),
        ("__MACOSX/backup/._U03 b.prs", b"junk"),
        ("notes.txt", b"junk"),
    )
    assert list(bf.decode_backup(data, 20).items()) == [(1, b"1"), (3, b"3")]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "not a backup"),
        (b"PK\x03\x04 broken", "not a backup"),
        (zipped(("readme.txt", b"")), "no preset"),
        (zipped(("U00 F.prs", b"")), "no such preset"),  # never F00
        (zipped(("U21 x.prs", b"")), "no such preset"),
        (zipped(("U01 a.prs", b"a"), ("U01 b.prs", b"b")), "two files"),
        (zipped(("U01 a.prs", bytes(10_000_000))), "too large"),  # 10 kB once compressed
        (zipped(*((f"{n}.txt", b"") for n in range(101))), "too many"),
    ],
)
def test_bad_backup_files(data: bytes, message: str) -> None:
    with pytest.raises(pf.PresetFileError, match=message):
        bf.decode_backup(data, 20)


def test_damaged_backup_file() -> None:
    good = bf.encode_backup([(1, "a", EDITOR_FILE.read_bytes())], DATE)
    for cut in range(0, len(good), 7):
        with pytest.raises(pf.PresetFileError):
            bf.decode_backup(good[:cut], 20)
    for at in range(0, len(good), 5):  # never anything else than PresetFileError
        broken = bytearray(good)
        broken[at] ^= 0xFF
        with contextlib.suppress(pf.PresetFileError):
            bf.decode_backup(bytes(broken), 20)
