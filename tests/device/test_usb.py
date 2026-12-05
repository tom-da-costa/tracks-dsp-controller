"""The DSP over USB (device/usb.py): reports, discovery, and a session over a faked hidraw node.

A ``SOCK_SEQPACKET`` socket pair keeps message boundaries, like a hidraw node keeps reports:
one end is the app's "hidraw node", the other is the DSP, played by the simulated device.
"""

import asyncio
import contextlib
import os
import socket
import sys
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest

from tracks_dsp_controller.device import usb
from tracks_dsp_controller.device.session import DeviceSession, DeviceStatus
from tracks_dsp_controller.device.transport import (
    DspConnection,
    TransportError,
    connection_for,
    is_usb,
)
from tracks_dsp_controller.protocol.framing import HOST, Frame, FrameDecoder, encode_frame
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE
from tracks_dsp_controller.server.settings import DspSpec, parse_dsp
from tracks_dsp_controller.simulator import Faults, SimulatedDevice, apply_scenario
from tracks_dsp_controller.simulator.device import Link
from tracks_dsp_controller.state.store import StateStore

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="hidraw: Linux")

P = DEFAULT_PROFILE.with_overrides({"timing": {"command_timeout_s": 0.2}})
HANDSHAKE = encode_frame(b"\x10")


# --- reports <-> frames -------------------------------------------------------------------------
def test_a_frame_goes_out_in_one_padded_report_with_id_0() -> None:
    (report,) = usb.reports_for(HANDSHAKE)
    assert len(report) == 1 + usb.REPORT_SIZE
    assert report[0] == 0
    assert report[1:].rstrip(b"\0") == HANDSHAKE


def test_a_longer_frame_is_split_over_reports() -> None:
    frame = encode_frame(bytes(100))
    reports = usb.reports_for(frame)
    assert len(reports) == 2
    assert all(len(r) == 65 and r[0] == 0 for r in reports)
    assert (reports[0][1:] + reports[1][1:])[: len(frame)] == frame


def test_the_padding_is_dropped() -> None:
    unpacker = usb.ReportUnpacker()
    reply = encode_frame(b"\x01", src=1, dst=HOST)
    assert unpacker.feed(reply.ljust(64, b"\0")) == reply
    assert unpacker.feed(bytes(64)) == b""  # an empty report holds nothing


def test_a_frame_longer_than_a_report_is_put_back_together() -> None:
    unpacker = usb.ReportUnpacker()
    frame = encode_frame(bytes(range(80)), src=1, dst=HOST)
    data = unpacker.feed(frame[:64]) + unpacker.feed(frame[64:].ljust(64, b"\0"))
    assert data == frame
    assert FrameDecoder().feed(data) == [Frame(1, HOST, bytes(range(80)))]


# --- finding a DSP ------------------------------------------------------------------------------
def _hidraw(root: Path, name: str, hid_id: str, hid_name: str = "", uniq: str = "") -> None:
    device = root / name / "device"
    device.mkdir(parents=True)
    lines = [f"HID_ID={hid_id}", f"HID_NAME={hid_name}", f"HID_UNIQ={uniq}"]
    (device / "uevent").write_text("\n".join(lines) + "\n")


def test_the_dsps_are_found_in_sysfs(tmp_path: Path) -> None:
    _hidraw(tmp_path, "hidraw10", "0003:00000168:00000821", "DSP", "B")
    _hidraw(tmp_path, "hidraw2", "0003:00000168:00000821", "DSP", "A")
    _hidraw(tmp_path, "hidraw0", "0003:0000046D:0000C52B", "Mouse")
    (tmp_path / "hidraw5").mkdir()  # no uevent
    found = usb.list_hidraw(tmp_path)
    assert found == [
        usb.UsbDevice("/dev/hidraw2", "DSP", "A"),
        usb.UsbDevice("/dev/hidraw10", "DSP", "B"),
    ]
    assert usb.list_hidraw(tmp_path / "missing") == []


def test_a_selector_names_a_dsp() -> None:
    devices = [usb.UsbDevice("/dev/hidraw2"), usb.UsbDevice("/dev/hidraw7")]
    assert usb.resolve("", devices) == "/dev/hidraw2"
    assert usb.resolve("2", devices) == "/dev/hidraw7"
    assert usb.resolve("/dev/hidraw9", []) == "/dev/hidraw9"
    with pytest.raises(TransportError, match="no DSP found on USB"):
        usb.resolve("", [])
    with pytest.raises(TransportError, match="2 found"):
        usb.resolve("3", devices)


def test_a_node_opens_for_one_program_only(tmp_path: Path) -> None:
    node = tmp_path / "hidraw0"
    node.write_bytes(b"")
    fd = usb.open_hidraw(str(node))
    try:
        with pytest.raises(usb.UsbBusyError, match="in use"):
            usb.open_hidraw(str(node))
    finally:
        os.close(fd)
    os.close(usb.open_hidraw(str(node)))  # free again


@pytest.mark.skipif(os.geteuid() == 0, reason="root opens anything")
def test_no_access_tells_how_to_allow_it(tmp_path: Path) -> None:
    node = tmp_path / "hidraw0"
    node.write_bytes(b"")
    node.chmod(0)
    with pytest.raises(TransportError, match="udev rule"):
        usb.open_hidraw(str(node))


# --- --dsp usb ----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "host", "device_id", "model"),
    [
        ("usb", "usb", None, "auto"),
        ("USB", "usb", None, "auto"),
        ("usb:2", "usb:2", None, "auto"),
        ("206@usb/3", "usb", 3, "206"),
        ("usb:/dev/hidraw3", "usb:/dev/hidraw3", None, "auto"),
        ("usb:/dev/hidraw3/2", "usb:/dev/hidraw3", 2, "auto"),
    ],
)
def test_dsp_on_usb_is_parsed(text: str, host: str, device_id: int | None, model: str) -> None:
    spec = parse_dsp(text)
    assert (spec.host, spec.device_id, spec.model) == (host, device_id, model)
    assert spec.usb
    assert spec.target == host


def test_only_usb_is_usb() -> None:
    assert not parse_dsp("usbdsp.local").usb
    assert not is_usb("192.168.1.5")
    assert DspSpec("dsp", "10.0.0.2").target == "10.0.0.2:9761"
    assert isinstance(connection_for("usb:2", 0, P), usb.UsbConnection)
    assert connection_for("usb:2", 0, P).target == "usb:2"
    assert type(connection_for("10.0.0.2", 9761, P)) is DspConnection


# --- a session over a faked hidraw node ---------------------------------------------------------
class FakeUsbDsp:
    """The simulated device behind the DSP end of a socket pair: reports in, reports out."""

    def __init__(self, device: SimulatedDevice) -> None:
        self.device = device
        self.requests: list[bytes] = []
        self.report_sizes: set[int] = set()
        self._ends: list[socket.socket] = []
        self._tasks: list[asyncio.Task[None]] = []

    async def plug(self, selector: str) -> usb.ReportStream:
        """The opener of ``UsbConnection``: a new "node" at each (re)connection."""
        app, dsp = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        dsp.setblocking(False)
        self._ends.append(dsp)
        self._tasks.append(asyncio.create_task(self._serve(dsp)))
        return usb.HidrawStream(app.detach())

    def unplug(self) -> None:
        for end in self._ends:
            end.close()
        self._ends.clear()

    async def _serve(self, end: socket.socket) -> None:
        loop = asyncio.get_running_loop()
        decoder = FrameDecoder()
        link = Link()  # the init sequence is needed again on each connection
        with contextlib.suppress(OSError):
            while report := await loop.sock_recv(end, 128):
                self.report_sizes.add(len(report))
                assert report[0] == usb.REPORT_ID
                for frame in decoder.feed(report[1:]):
                    self.requests.append(frame.payload)
                    reply = self.device.handle(frame.payload, link)
                    if reply.response is not None:
                        out = Frame(frame.dst, HOST, reply.response.encode()).encode()
                        await loop.sock_sendall(end, out.ljust(usb.REPORT_SIZE, b"\0"))

    async def close(self) -> None:
        self.unplug()
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)


def make_device() -> SimulatedDevice:
    device = SimulatedDevice(P)
    device.timing.default_s = 0.0
    apply_scenario("demo", device, Faults())
    return device


@pytest.fixture
async def dsp() -> AsyncIterator[FakeUsbDsp]:
    fake = FakeUsbDsp(make_device())
    yield fake
    await fake.close()


def usb_session(dsp: FakeUsbDsp) -> DeviceSession:
    factory: Callable[[], Any] = lambda: usb.UsbConnection("", P, opener=dsp.plug)  # noqa: E731
    return DeviceSession(
        "usb",
        0,
        P,
        StateStore(),
        meter_rate_hz=10,
        reconnect_min_s=0.05,
        reconnect_max_s=0.2,
        connection_factory=factory,
    )


async def test_a_session_runs_over_usb(dsp: FakeUsbDsp) -> None:
    session = usb_session(dsp)
    await session.start()
    try:
        await session.wait_online(5)
        assert session.info.model == "DSP408"
        assert session.store.state.preset_name == "Demo 3-way"
        await session.write("outputs.0.gain_db", -6.0, "c")
        assert dsp.device.live.outputs[0].gain == 220
        assert dsp.report_sizes == {1 + usb.REPORT_SIZE}
    finally:
        await session.stop()


async def test_the_session_reconnects_when_the_cable_is_plugged_again(dsp: FakeUsbDsp) -> None:
    session = usb_session(dsp)
    statuses: list[DeviceStatus] = []
    session.on_status(lambda status, _error: statuses.append(status))
    await session.start()
    try:
        await session.wait_online(5)
        dsp.unplug()
        for _ in range(100):
            if DeviceStatus.ONLINE in statuses[statuses.index(DeviceStatus.ONLINE) + 1 :]:
                break
            await asyncio.sleep(0.05)
        after = statuses[statuses.index(DeviceStatus.ONLINE) + 1 :]
        assert after[0] is not DeviceStatus.ONLINE  # it noticed the unplug
        assert DeviceStatus.ONLINE in after  # and came back on the new "node"
    finally:
        await session.stop()


async def test_probe_style_requests_over_usb(dsp: FakeUsbDsp) -> None:
    async with usb.UsbConnection("", P, opener=dsp.plug) as conn:
        reply = await conn.request_raw(b"\x10")
        assert reply.from_device
        assert dsp.requests == [b"\x10"]
        assert conn.target == "usb"


async def test_a_dsp_that_does_not_open_is_a_transport_error() -> None:
    async def missing(selector: str) -> usb.ReportStream:
        raise FileNotFoundError(2, "No such device")

    with pytest.raises(TransportError, match="cannot open the DSP on USB"):
        await usb.UsbConnection("", P, opener=missing).connect()


# --- Windows and macOS: hidapi ------------------------------------------------------------------
class FakeHidapiDevice:
    def __init__(self) -> None:
        self.reports: list[bytes] = []
        self.written: list[bytes] = []
        self.closed = False

    def read(self, size: int, timeout_ms: int) -> list[int]:
        if self.closed:
            raise ValueError("not open")
        if self.reports:
            return list(self.reports.pop(0))
        import time

        time.sleep(timeout_ms / 1000 / 10)
        return []

    def write(self, data: bytes) -> int:
        self.written.append(bytes(data))
        return len(data)

    def close(self) -> None:
        self.closed = True


async def test_hidapi_stream_moves_reports() -> None:
    device = FakeHidapiDevice()
    reply = encode_frame(b"\x01", src=1, dst=HOST)
    device.reports.append(reply.ljust(64, b"\0"))
    stream = usb.HidapiStream(device)
    try:
        assert await asyncio.wait_for(stream.read(), 1) == reply
        stream.write(HANDSHAKE)
        assert device.written == usb.reports_for(HANDSHAKE)
    finally:
        stream.close()
    assert device.closed
    assert await stream.read() == b""
    assert stream.is_closing()


# --- tracks-dsp-controller usb ------------------------------------------------------------------
def test_the_usb_command_lists_the_dsps(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tracks_dsp_controller import cli

    monkeypatch.setattr(usb, "list_devices", lambda: [])
    assert cli.main(["usb"]) == 1
    assert "No DSP found on USB" in capsys.readouterr().out

    found = [usb.UsbDevice("/dev/hidraw2", "DSP", "A1"), usb.UsbDevice("/dev/hidraw7")]
    monkeypatch.setattr(usb, "list_devices", lambda: found)
    assert cli.main(["usb"]) == 0
    out = capsys.readouterr().out
    assert "--dsp usb:1  /dev/hidraw2  (DSP A1)" in out
    assert "--dsp usb:2  /dev/hidraw7" in out
    assert "udev rule" in out  # those nodes do not exist here: no access


def test_proxy_refuses_usb(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    from tracks_dsp_controller import cli

    assert cli.main(["proxy", "--dsp", "usb", "--log", str(tmp_path / "f.jsonl")]) == 1
    assert "not on USB" in capsys.readouterr().err


def test_dsp_usb_is_not_the_usb_command() -> None:
    from tracks_dsp_controller import cli

    assert cli._with_default_command(["--dsp", "usb"]) == ["serve", "--dsp", "usb"]
    assert cli._with_default_command(["usb"]) == ["usb"]
    assert cli._with_default_command(["--log-level", "debug", "usb"]) == [
        "--log-level",
        "debug",
        "usb",
    ]
    assert cli._with_default_command(["probe", "--dsp", "usb", "info"])[0] == "probe"
