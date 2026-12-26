"""Server configuration (from the CLI / environment) and live settings."""

from __future__ import annotations

import re
import secrets
from collections.abc import Collection
from dataclasses import dataclass, field, replace

from tracks_dsp_controller.device.transport import is_usb
from tracks_dsp_controller.protocol.codecs import normalise_device_code

DEFAULT_PIN = "0000"
VIEW_PIN_OFF = "off"  # --view-pin off: no read-only access
VIEW_PIN_DIGITS = 6


def view_pin_for(value: str | None, pin: str) -> tuple[str | None, bool]:
    """The view code from --view-pin: (code, generated).

    Unset or empty: a random code, new at each start (it can always be read in the app's
    Settings by a full session, and is printed at start). ``off``: no read-only access.
    """
    if value is not None and value.strip().lower() == VIEW_PIN_OFF:
        return None, False
    if value:
        return value, False
    while True:
        code = "".join(secrets.choice("0123456789") for _ in range(VIEW_PIN_DIGITS))
        if code != pin:
            return code, True


DEFAULT_DSP_PORT = 9761
MODEL_CHOICES = ("auto", "408", "206", "204")
# In place of a DSP's address: a simulated DSP runs inside this process.
DEMO_HOST = "demo"
# In place of a DSP's address: the DSP is on USB (usb, usb:N, usb:PATH; device/usb.py).
USB_HOST = "usb"
# The name of a DSP given without one: "dsp", then "dsp2", "dsp3"…
DEFAULT_DSP_NAME = "dsp"
# A DSP's name is its id in the API (/ws?device=NAME) and its label in the UI.
DSP_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,23}")
# The addresses accepted from a client (parse_client_dsp): a host name or an IP address, or a
# DSP on USB by its number. Not usb:PATH: the server would open, and write to, any file named.
CLIENT_HOST = re.compile(r"[A-Za-z0-9_.:%-]{1,253}")
CLIENT_USB = re.compile(r"usb(:[0-9]{1,3})?", re.IGNORECASE)


@dataclass(frozen=True)
class DspSpec:
    """One DSP to control: ``--dsp [NAME=][MODEL@]HOST[:PORT][/ID][#CODE]``; ``HOST`` may be
    ``demo``, or ``usb[:SELECTOR]`` for a DSP on USB (then without a port)."""

    name: str
    host: str
    port: int = DEFAULT_DSP_PORT
    device_id: int | None = None  # the ID number set on the DSP; None = search for it
    model: str = "auto"
    # The code of a DSP locked with one (#CODE); never shown (repr) nor sent to clients.
    code: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not DSP_NAME.fullmatch(self.name):
            raise ValueError(
                f"DSP name {self.name!r}: 1-24 letters, digits, '.', '_' or '-' "
                "(starting with a letter or a digit)"
            )
        if not self.host:
            raise ValueError(f"DSP {self.name}: the address is required (or demo)")
        if not 1 <= self.port <= 65535:
            raise ValueError(f"DSP {self.name}: the port must be 1-65535")
        if self.device_id is not None and not 1 <= self.device_id <= 250:
            raise ValueError(f"DSP {self.name}: the device ID must be 1-250")
        if self.model not in MODEL_CHOICES:
            raise ValueError(f"DSP {self.name}: the model must be auto, 408, 206 or 204")
        if self.code is not None:
            try:
                object.__setattr__(self, "code", normalise_device_code(self.code))
            except ValueError as exc:
                raise ValueError(f"DSP {self.name}: {exc}") from None

    @property
    def demo(self) -> bool:
        """A simulated DSP, inside this process (``demo`` in place of the address)."""
        return self.host.lower() == DEMO_HOST

    @property
    def usb(self) -> bool:
        """A DSP on USB (``usb`` or ``usb:SELECTOR`` in place of the address)."""
        return is_usb(self.host)

    @property
    def target(self) -> str:
        if self.demo:
            return DEMO_HOST
        return self.host if self.usb else f"{self.host}:{self.port}"


def parse_dsp(
    text: str,
    *,
    name: str = DEFAULT_DSP_NAME,
    device_id: int | None = None,
    model: str = "auto",
) -> DspSpec:
    """Parse ``[NAME=][MODEL@]HOST[:PORT][/ID][#CODE]``; the keyword arguments are the defaults.

    ``usb[:SELECTOR][/ID]`` in place of ``HOST[:PORT]``: a DSP on USB; the selector is a
    number or a path (``usb:/dev/hidraw3``), so only a number after its last ``/`` is an ID."""
    rest = text.strip()
    if "=" in rest:
        name, _, rest = rest.partition("=")
    rest, code = _split_code(rest)
    if "@" in rest:
        model, _, rest = rest.partition("@")
    if is_usb(rest):
        head, _, id_text = rest.rpartition("/")
        if head and id_text.isdigit() and head.lower() != USB_HOST + ":":
            rest, device_id = head, _number(id_text, f"DSP {name}: the device ID")
        selector = rest.partition(":")[2]
        host = f"{USB_HOST}:{selector}" if selector else USB_HOST
        return DspSpec(name, host, DEFAULT_DSP_PORT, device_id, model or "auto", code)
    if "/" in rest:
        rest, _, id_text = rest.partition("/")
        device_id = _number(id_text, f"DSP {name}: the device ID")
    host, port = rest, DEFAULT_DSP_PORT
    if rest.startswith("["):  # [IPv6]:port
        host, _, port_text = rest[1:].partition("]")
        if port_text:
            port = _number(port_text.removeprefix(":"), f"DSP {name}: the port")
    elif rest.count(":") == 1:  # not an IPv6 address without a port
        host, _, port_text = rest.partition(":")
        port = _number(port_text, f"DSP {name}: the port")
    return DspSpec(name, host, port, device_id, model or "auto", code)


def _split_code(text: str) -> tuple[str, str | None]:
    """``text`` without its ``#CODE``, and the code (checked by ``DspSpec``).

    The path of a USB device on Windows (``\\\\?\\hid#vid_0168…``) has ``#`` of its own: there,
    only a last ``#`` followed by exactly 4 letters or digits starts a code."""
    if "\\" in text:
        match = re.fullmatch(r"(.*)#([0-9A-Za-z]{4})", text)
        return (match[1], match[2]) if match else (text, None)
    rest, separator, code = text.partition("#")
    return rest, code if separator else None


def parse_dsps(
    items: list[str], *, device_id: int | None = None, model: str = "auto"
) -> list[DspSpec]:
    """Parse the ``--dsp`` values; one value may hold several, separated by commas or spaces
    (the ``TDSP_DSP`` environment variable). DSPs without a name get ``dsp``, ``dsp2``…"""
    specs = []
    unnamed = 0
    for item in items:
        for part in re.split(r"[,\s]+", item):
            if not part:
                continue
            name = DEFAULT_DSP_NAME
            if "=" not in part:
                unnamed += 1
                name = DEFAULT_DSP_NAME if unnamed == 1 else f"{DEFAULT_DSP_NAME}{unnamed}"
            specs.append(parse_dsp(part, name=name, device_id=device_id, model=model))
    return specs


def parse_client_dsp(
    address: str,
    *,
    name: str | None = None,
    model: str = "auto",
    code: str | None = None,
    taken: Collection[str] = (),
) -> DspSpec:
    """The DSP a client asks to add: ``address`` as in ``--dsp``, but a DSP on USB only by its
    number. Without a name it gets the first of ``dsp``, ``dsp2``… that is not ``taken``."""
    if not name:
        used = {n.lower() for n in taken}
        name, n = DEFAULT_DSP_NAME, 1
        while name in used:
            n += 1
            name = f"{DEFAULT_DSP_NAME}{n}"
    spec = parse_dsp(address, name=name, model=model)
    if spec.usb:
        if not CLIENT_USB.fullmatch(spec.host):
            raise ValueError("a DSP on USB is added by its number: usb, usb:2…")
    elif not CLIENT_HOST.fullmatch(spec.host):
        raise ValueError(f"{spec.host!r} is not a host name or an IP address")
    return replace(spec, code=code) if code else spec


def _number(text: str, what: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"{what} must be a number, not {text!r}") from None


@dataclass
class ServerConfig:
    # The DSPs to control, in the order given (--dsp, repeatable): at least one.
    dsps: list[DspSpec] = field(default_factory=list)
    host: str = "0.0.0.0"
    port: int = 8080
    pin: str = DEFAULT_PIN
    view_pin: str | None = None  # opens read-only sessions (--view-pin; view_pin_for)
    view_pin_generated: bool = False  # made up at start: printed, and shown in Settings
    meter_rate_hz: float = 5.0
    lock_idle_timeout_s: float = 120.0
    resync_interval_s: float = 0.0  # 0 = off
    command_timeout_s: float | None = None
    experimental: bool = False
    demo_scenario: str = "demo"  # presets and signals of the simulated (demo) DSPs
    tls: bool = False  # served over HTTPS: the session cookie is Secure

    def __post_init__(self) -> None:
        if not self.dsps:
            raise ValueError("--dsp is required: the DSP's address, or demo (repeatable)")
        if not self.pin:
            raise ValueError("the access code must not be empty")
        if self.view_pin == "":
            self.view_pin = None
        if self.view_pin is not None and self.view_pin == self.pin:
            raise ValueError("--view-pin must differ from --pin")
        if self.lock_idle_timeout_s <= 0:
            raise ValueError("--lock-idle-timeout must be > 0")
        if self.resync_interval_s < 0:
            raise ValueError("--resync-interval must be >= 0")
        names = [spec.name.lower() for spec in self.dsps]
        if len(set(names)) != len(names):
            raise ValueError("every --dsp needs its own name (NAME=…)")

    def allow_unverified(self, spec: DspSpec) -> bool:
        """Unverified parameters are allowed on a simulated DSP, or with --experimental."""
        return spec.demo or self.experimental
