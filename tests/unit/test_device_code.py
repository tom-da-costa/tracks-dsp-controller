"""DSP locked with a code (PROTOCOL.md §5.1): the code, the lock flag, the simulated DSP, the
server configuration."""

import pytest

from tracks_dsp_controller.protocol import commands as cmd
from tracks_dsp_controller.protocol import responses as rsp
from tracks_dsp_controller.protocol.codecs import normalise_device_code
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE, ProfileError
from tracks_dsp_controller.server.settings import DspSpec, apply_codes, parse_dsps
from tracks_dsp_controller.simulator import SimulatedDevice
from tracks_dsp_controller.simulator.device import Link

P = DEFAULT_PROFILE


def H(text: str) -> bytes:
    return bytes.fromhex(text)


def test_device_code_is_four_digits_or_capital_letters() -> None:
    assert normalise_device_code("1234") == "1234"
    assert normalise_device_code(" a1ba ") == "A1BA"  # as typed: upper-cased, trimmed
    for bad in ("", "123", "12345", "12-4", "12é4", "１２３４"):
        with pytest.raises(ValueError, match="4 characters"):
            normalise_device_code(bad)
    assert cmd.SubmitPin("A1BA").encode(P) == H("2d 00 41 31 42 41")
    with pytest.raises(cmd.CommandError):
        cmd.SubmitPin("a1ba").encode(P)  # the request carries the normalised code only
    with pytest.raises(cmd.CommandError):
        cmd.SubmitPin("12").encode(P)


def test_lock_flag_of_the_status_reply() -> None:
    assert not rsp.Status(H("00 27 0f 00 00 00")).locked(P)
    assert rsp.Status(H("00 27 0f 00 00 01")).locked(P)  # 206 capture after a code was set
    assert not rsp.Status(H("00 27")).locked(P)  # too short: no lock information
    assert not rsp.Status(H("00 27 0f 00 00 01")).locked(
        P.with_overrides({"device": {"lock_flag_byte": 3}})
    )
    with pytest.raises(ProfileError, match="lock_flag_byte"):
        P.with_overrides({"device": {"lock_flag_byte": -1}})


def ask(device: SimulatedDevice, request: cmd.Request, link: Link) -> rsp.Response | None:
    return device.handle(request.encode(P), link).response


def test_simulated_dsp_waits_for_its_code_on_each_connection() -> None:
    device = SimulatedDevice(P, device_code="a1ba")
    assert device.device_code == "A1BA"
    first = Link()
    assert isinstance(ask(device, cmd.Handshake(), first), rsp.HandshakeReply)
    assert isinstance(ask(device, cmd.GetDeviceInfo(), first), rsp.DeviceInfo)
    status = ask(device, cmd.GetStatus(), first)
    assert isinstance(status, rsp.Status)
    assert status.locked(P)
    # nothing else is answered before the code
    assert ask(device, cmd.GetPresetHeader(), first) is None
    assert ask(device, cmd.ReadConfigPage(0), first) is None
    assert ask(device, cmd.SetMute(4, True), first) is None
    assert ask(device, cmd.SubmitPin("1234"), first) == rsp.PinResult(False)
    assert ask(device, cmd.GetPresetHeader(), first) is None
    assert ask(device, cmd.SubmitPin("A1BA"), first) == rsp.PinResult(True)
    status = ask(device, cmd.GetStatus(), first)
    assert isinstance(status, rsp.Status)
    assert not status.locked(P)
    assert isinstance(ask(device, cmd.GetPresetHeader(), first), rsp.PresetHeader)
    # another connection is locked until it gives the code too
    second = Link()
    ask(device, cmd.Handshake(), second)
    assert ask(device, cmd.GetActivePreset(), second) is None


def test_simulated_dsp_without_a_code_is_never_locked() -> None:
    device = SimulatedDevice(P)
    link = Link()
    ask(device, cmd.Handshake(), link)
    status = ask(device, cmd.GetStatus(), link)
    assert isinstance(status, rsp.Status)
    assert not status.locked(P)
    assert ask(device, cmd.SubmitPin("1234"), link) == rsp.PinResult(True)


def test_codes_of_the_dsps() -> None:
    specs = parse_dsps(["main=10.0.0.1", "delay=10.0.0.2", "mon=10.0.0.3"])
    # a named code for its DSP; a code without a name for every other one
    coded = apply_codes(specs, ["main=1234, a1ba"])
    assert [s.code for s in coded] == ["1234", "A1BA", "A1BA"]
    assert [s.code for s in apply_codes(specs, ["delay=0000"])] == [None, "0000", None]
    assert apply_codes(specs, [""]) == specs
    assert "1234" not in repr(coded[0])  # never printed
    with pytest.raises(ValueError, match="no DSP is named"):
        apply_codes(specs, ["other=1234"])
    with pytest.raises(ValueError, match="DSP main: the DSP code"):
        apply_codes(specs, ["main=12"])
    with pytest.raises(ValueError, match="4 characters"):
        DspSpec("a", "h", code="toolong")
