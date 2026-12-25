"""The DSP over USB: a HID device that carries the same frames as TCP (docs/PROTOCOL.md §1).

A DSP 408, 206 or 204 enumerates as a USB HID device, VID ``0168`` / PID ``0821``, with no
driver. Its reports are 64 bytes and unnumbered (report ID 0 on write). Each report carries one
frame from byte 0, padded with zeros: the same bytes as over TCP. These facts come from
Givou/BetterDSPControl (a real DSP 204 over USB) and IMBArator/miniDSP-Linux (DSP 4x4 Mini);
this project has not verified them on a DSP 408 yet.

``UsbConnection`` turns the reports into the byte stream ``DspConnection`` reads, so the
framing on ``LEN``, the pipeline and the session do not know which link they use.

- **Linux**: the kernel's ``/dev/hidraw*`` node, no extra package. It is locked (``flock``) so
  two programs cannot talk to the DSP at the same time.
- **Windows, macOS**: the ``hidapi`` package (installed on those systems only).

A DSP is chosen with ``--dsp usb[:SELECTOR]``: no selector = the first one found, a number = the
Nth one (``tracks-dsp-controller usb`` lists them), anything else = its path.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import sys
import threading
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tracks_dsp_controller.device.transport import (
    ByteReader,
    ByteWriter,
    DspConnection,
    TransportError,
)
from tracks_dsp_controller.protocol.framing import HEADER_SIZE, STX, TRAILER_SIZE
from tracks_dsp_controller.protocol.profile import ProtocolProfile

log = logging.getLogger(__name__)

VENDOR_ID = 0x0168
PRODUCT_ID = 0x0821
REPORT_SIZE = 64  # data bytes of a report, without the report ID
REPORT_ID = 0x00  # the DSP's reports are unnumbered: ID 0, sent before the data on write

SYSFS_HIDRAW = Path("/sys/class/hidraw")
LINUX = sys.platform.startswith("linux")

# The hint when a DSP is found but cannot be opened (Linux: hidraw nodes are root-only).
UDEV_HINT = (
    "allow it with a udev rule, e.g. in /etc/udev/rules.d/60-tracks-dsp.rules: "
    'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0168", ATTRS{idProduct}=="0821", '
    'MODE="0660", TAG+="uaccess" (then unplug and plug the DSP again)'
)


class UsbBusyError(TransportError):
    """Another program has the DSP open."""


@dataclass(frozen=True, slots=True)
class UsbDevice:
    """A DSP found on USB."""

    path: str  # what opens it: /dev/hidrawN on Linux, the hidapi path elsewhere
    product: str = ""
    serial: str = ""


# --- reports <-> frames -------------------------------------------------------------------------
def reports_for(data: bytes) -> list[bytes]:
    """The output reports that carry ``data`` (one frame): report ID 0, then the frame in
    64-byte pieces padded with zeros. Every frame of the protocol fits in one report."""
    pieces = [data[i : i + REPORT_SIZE] for i in range(0, len(data), REPORT_SIZE)] or [b""]
    return [bytes((REPORT_ID,)) + piece.ljust(REPORT_SIZE, b"\0") for piece in pieces]


class ReportUnpacker:
    """The frame bytes in the input reports, without their zero padding.

    A report holds one frame from byte 0, ``LEN + 8`` bytes long. Should a frame be longer than
    a report, the next reports hold the rest (not seen: no frame of the protocol is). A report
    that does not start a frame (all zeros) holds nothing. The frame decoder resynchronises on
    anything else, so this only keeps the padding out of its counters.
    """

    def __init__(self) -> None:
        self._missing = 0  # bytes of the current frame still to come in the next reports

    def feed(self, report: bytes) -> bytes:
        if self._missing:
            data = report[: self._missing]
            self._missing -= len(data)
            return data
        if not report.startswith(STX) or len(report) < HEADER_SIZE:
            return b""
        size = HEADER_SIZE + report[4] + TRAILER_SIZE
        data = report[:size]
        self._missing = size - len(data)
        return data

    def reset(self) -> None:
        self._missing = 0


# --- the byte stream over reports ---------------------------------------------------------------
class ReportStream:
    """A ``ByteReader`` and ``ByteWriter`` over a HID device: frames in, reports out.

    Subclasses deliver the input reports (``_report``, then ``_lost`` when the device goes away)
    and send one output report (``_send``)."""

    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._unpacker = ReportUnpacker()
        self._closing = False
        self._eof = False

    # called on the event loop
    def _report(self, report: bytes) -> None:
        data = self._unpacker.feed(report)
        if data:
            self._queue.put_nowait(data)

    def _lost(self) -> None:
        if not self._eof:
            self._eof = True
            self._queue.put_nowait(b"")  # what a closed TCP connection reads

    async def read(self, n: int = -1) -> bytes:
        if self._eof and self._queue.empty():
            return b""
        return await self._queue.get()

    def write(self, data: bytes) -> None:
        if self._closing:
            raise ConnectionError("the USB link is closed")
        for report in reports_for(data):
            self._send(report)

    def _send(self, report: bytes) -> None:
        raise NotImplementedError

    async def drain(self) -> None:
        return None

    def is_closing(self) -> bool:
        return self._closing or self._eof

    def close(self) -> None:
        self._closing = True
        self._lost()

    async def wait_closed(self) -> None:
        return None


class HidrawStream(ReportStream):
    """Linux: a ``/dev/hidraw*`` node, read from the event loop (one ``read`` = one report)."""

    def __init__(self, fd: int) -> None:
        super().__init__()
        self._fd: int | None = fd
        os.set_blocking(fd, False)
        self._loop.add_reader(fd, self._readable)

    def _readable(self) -> None:
        while self._fd is not None:
            try:
                report = os.read(self._fd, REPORT_SIZE + 1)
            except BlockingIOError:
                return
            except OSError as exc:  # ENODEV: unplugged
                log.info("USB link lost: %s", exc)
                report = b""
            if not report:
                self._release()
                self._lost()
                return
            self._report(report)

    def _send(self, report: bytes) -> None:
        if self._fd is None:
            raise ConnectionError("the USB link is closed")
        # hidraw takes the report ID first (0 for unnumbered reports) and returns without it.
        os.write(self._fd, report)

    def _release(self) -> None:
        fd, self._fd = self._fd, None
        if fd is not None:
            self._loop.remove_reader(fd)
            os.close(fd)  # also releases the flock

    def close(self) -> None:
        self._release()
        super().close()


class HidapiStream(ReportStream):
    """Windows and macOS: a ``hid.device`` of the hidapi package, read by a thread."""

    POLL_MS = 200  # how long a read blocks, so the thread notices the close

    def __init__(self, device: Any) -> None:
        super().__init__()
        self._device = device
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="usb-read", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                report = self._device.read(REPORT_SIZE + 1, self.POLL_MS)
                if report:
                    self._loop.call_soon_threadsafe(self._report, bytes(report))
        except (OSError, ValueError) as exc:  # unplugged, or closed under it
            if not self._stop.is_set():
                log.info("USB link lost: %s", exc)
        with contextlib.suppress(RuntimeError):  # the loop is closed
            self._loop.call_soon_threadsafe(self._lost)

    def _send(self, report: bytes) -> None:
        if self._device.write(report) < 0:
            raise ConnectionError("USB write failed")

    def close(self) -> None:
        if not self._stop.is_set():
            self._stop.set()
            self._thread.join(timeout=2 * self.POLL_MS / 1000)
            with contextlib.suppress(OSError, ValueError):
                self._device.close()
        super().close()


# --- finding and opening a DSP ------------------------------------------------------------------
def _hidapi() -> Any:
    try:
        import hid  # type: ignore[import-not-found,unused-ignore]
    except ImportError as exc:
        raise TransportError(
            "USB needs the hidapi package on this system (pip install hidapi)"
        ) from exc
    return hid


def list_hidraw(root: Path = SYSFS_HIDRAW) -> list[UsbDevice]:
    """Linux: the DSPs among the hidraw nodes, from sysfs (no access to the nodes needed)."""
    found = []
    nodes = root.glob("hidraw*") if root.is_dir() else []
    for node in sorted(nodes, key=lambda p: int(re.sub(r"\D", "", p.name) or 0)):
        try:
            text = (node / "device" / "uevent").read_text()
        except OSError:
            continue
        fields = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
        ids = fields.get("HID_ID", "").split(":")  # bus:vendor:product, in hex
        try:
            vendor, product = int(ids[1], 16), int(ids[2], 16)
        except (IndexError, ValueError):
            continue
        if (vendor, product) == (VENDOR_ID, PRODUCT_ID):
            name, serial = fields.get("HID_NAME", ""), fields.get("HID_UNIQ", "")
            found.append(UsbDevice(f"/dev/{node.name}", name, serial))
    return found


def list_devices() -> list[UsbDevice]:
    """The DSPs connected over USB, in a stable order (the numbers of ``--dsp usb:N``)."""
    if LINUX:
        return list_hidraw()
    found = []
    for info in _hidapi().enumerate(VENDOR_ID, PRODUCT_ID):
        path = info.get("path", b"")
        found.append(
            UsbDevice(
                path.decode(errors="replace") if isinstance(path, bytes) else str(path),
                info.get("product_string") or "",
                info.get("serial_number") or "",
            )
        )
    return sorted(found, key=lambda d: d.path)


def resolve(selector: str, devices: list[UsbDevice]) -> str:
    """The path of the DSP ``selector`` names: "" = the first, ``N`` = the Nth, else a path."""
    if selector and not selector.isdigit():
        return selector
    index = int(selector or 1)
    if not devices:
        raise TransportError(
            "no DSP found on USB (VID 0168, PID 0821): is it plugged in and switched on?"
        )
    if not 1 <= index <= len(devices):
        raise TransportError(f"no DSP number {index} on USB: {len(devices)} found")
    return devices[index - 1].path


def open_hidraw(path: str) -> int:
    """Open a hidraw node for this process alone (``flock``); return its descriptor."""
    import fcntl

    try:
        fd = os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
    except PermissionError as exc:
        raise TransportError(f"no access to the DSP on USB ({path}): {UDEV_HINT}") from exc
    except OSError as exc:
        raise TransportError(f"cannot open the DSP on USB ({path}): {exc.strerror}") from exc
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd)
        raise UsbBusyError(
            f"the DSP on USB ({path}) is in use by another program (another instance of this one?)"
        ) from exc
    return fd


async def open_stream(selector: str) -> ReportStream:
    """Find and open the DSP ``selector`` names (``resolve``)."""
    if LINUX:
        path = resolve(selector, await asyncio.to_thread(list_hidraw))
        return HidrawStream(await asyncio.to_thread(open_hidraw, path))
    hid = _hidapi()
    path = resolve(selector, await asyncio.to_thread(list_devices))
    device = hid.device()
    try:
        await asyncio.to_thread(device.open_path, path.encode())
    except (OSError, ValueError) as exc:
        raise TransportError(
            f"cannot open the DSP on USB ({path}): {exc} (is another program using it?)"
        ) from exc
    device.set_nonblocking(False)
    return HidapiStream(device)


type StreamOpener = Callable[[str], Awaitable[ReportStream]]


class UsbConnection(DspConnection):
    """A ``DspConnection`` to a DSP on USB: the same frames, carried by HID reports."""

    def __init__(
        self,
        selector: str,
        profile: ProtocolProfile,
        *,
        connect_timeout: float = 5.0,
        opener: StreamOpener | None = None,
    ) -> None:
        super().__init__("usb", 0, profile, connect_timeout=connect_timeout)
        self.selector = selector
        self._opener = opener or open_stream

    @property
    def target(self) -> str:
        return f"usb:{self.selector}" if self.selector else "usb"

    async def _open(self) -> tuple[ByteReader, ByteWriter]:
        try:
            stream = await asyncio.wait_for(self._opener(self.selector), self.connect_timeout)
        except TimeoutError as exc:
            raise TransportError("the DSP on USB does not open") from exc
        except TransportError:
            raise
        except OSError as exc:
            raise TransportError(f"cannot open the DSP on USB: {exc}") from exc
        return stream, stream
