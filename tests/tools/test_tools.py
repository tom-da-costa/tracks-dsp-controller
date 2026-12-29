"""probe, proxy and the CLI, against the simulator."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from tracks_dsp_controller import cli
from tracks_dsp_controller.device.transport import DspConnection, TransportTimeoutError
from tracks_dsp_controller.framelog import FrameLog
from tracks_dsp_controller.protocol import backup_file as bf
from tracks_dsp_controller.protocol import commands as c
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol import preset_file as pf
from tracks_dsp_controller.protocol import responses as r
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE as P
from tracks_dsp_controller.protocol.profile import load_profile
from tracks_dsp_controller.simulator import Faults, SimulatedDevice, SimulatorServer, apply_scenario
from tracks_dsp_controller.simulator import cli as sim_cli
from tracks_dsp_controller.tools import probe
from tracks_dsp_controller.tools.proxy import ProxyServer


@pytest.fixture
async def sim() -> AsyncIterator[SimulatorServer]:
    device = SimulatedDevice(P)
    device.timing.default_s = 0.0
    apply_scenario("demo", device, Faults())
    async with SimulatorServer(device, port=0) as server:
        yield server


async def test_read_info(sim: SimulatorServer) -> None:
    async with DspConnection("127.0.0.1", sim.bound_port, P) as conn:
        summary = await probe.read_info(conn)
    assert summary.identity == "DSP408 V0104P"
    assert summary.active_slot == 1
    assert summary.preset_names[:2] == ["Demo 4-way", "Mono Sub"]
    text = probe.format_info(summary)
    assert "active     : U01" in text
    assert "U02 Mono Sub" in text


async def test_dump_config_matches_the_device(sim: SimulatorServer) -> None:
    quick = P.with_overrides({"timing": {"command_timeout_max_s": 0.5}})  # no long backoff
    async with DspConnection("127.0.0.1", sim.bound_port, quick) as conn:
        with pytest.raises(TransportTimeoutError):  # like the 408: nothing before the init
            await probe.read_config_blob(conn)
        await probe.read_info(conn)
        blob = await probe.read_config_blob(conn)
    assert blob == sim.device.config_blob
    assert cm.decode_config(blob).preset_name == "Demo 4-way"


async def test_meters_and_raw(sim: SimulatorServer) -> None:
    async with DspConnection("127.0.0.1", sim.bound_port, P) as conn:
        await probe.read_info(conn)
        data = await probe.read_meters(conn)
        text = probe.format_meters(data, P)
        assert text.splitlines()[0].startswith("chan")
        assert "Out8" in text
        assert "tail" in text
        assert (await probe.send_raw(conn, bytes.fromhex("34 04 c8 00"))).endswith("Ack()")
    assert sim.device.live.outputs[0].gain == 200
    assert "cannot decode" in probe.format_meters(b"\x00", P)


def test_format_diff() -> None:
    before = cm.default_config().image
    edited = bytearray(before)
    edited[cm.output_offset(1) + 8] = 0x0F
    assert probe.format_diff(before, before) == "no difference"
    assert "out1.matrix" in probe.format_diff(before, bytes(edited))


def test_expect_raises_on_wrong_reply() -> None:
    with pytest.raises(probe.ProbeError, match="expected"):
        probe._expect(r.Ack(), r.DeviceInfo)


async def test_proxy_forwards_and_logs(sim: SimulatorServer, tmp_path: Path) -> None:
    log_path = tmp_path / "frames.jsonl"
    frame_log = FrameLog(log_path, P)
    async with ProxyServer(
        "127.0.0.1", sim.bound_port, frame_log, listen_host="127.0.0.1", listen_port=0
    ) as proxy:
        async with DspConnection("127.0.0.1", proxy.bound_port, P) as conn:
            assert await conn.request(c.SetMute(5, True)) == r.Ack()
            info = await conn.request(c.GetDeviceInfo())
            assert isinstance(info, r.DeviceInfo)
        await asyncio.sleep(0.05)
    frame_log.close()
    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    assert [rec["dir"] for rec in records] == ["host->dsp", "dsp->host"] * 2
    assert "SetMute" in records[0]["decoded"]
    assert "DeviceInfo" in records[3]["decoded"]
    assert sim.device.live.outputs[1].mute


async def test_backup_presets(sim: SimulatorServer) -> None:
    async with DspConnection("127.0.0.1", sim.bound_port, P) as conn:
        await probe.read_info(conn)
        data, lines = await probe.backup_presets(conn, "DSP408 V0104P")
        files = bf.decode_backup(data, 20)
        assert len(lines) == 20
        assert lines[0] == "U01 Demo 4-way     saved"
        assert lines[19] == "U20 Default Preset factory settings, left out"
        assert pf.preset_name(pf.decode_preset_file(files[1], "408", cm.LAYOUT_408)) == "Demo 4-way"
        conn.profile = load_profile(model="204")
        with pytest.raises(ValueError, match="not known"):
            await probe.backup_presets(conn, "DSP204 V0104P")


async def test_proxy_without_dsp(tmp_path: Path) -> None:
    frame_log = FrameLog(tmp_path / "f.jsonl", P)
    async with ProxyServer(
        "127.0.0.1", 1, frame_log, listen_host="127.0.0.1", listen_port=0
    ) as proxy:
        reader, writer = await asyncio.open_connection("127.0.0.1", proxy.bound_port)
        assert await reader.read() == b""  # closed: the DSP is unreachable
        writer.close()
    frame_log.close()


def test_proxy_bound_port_requires_running() -> None:
    with pytest.raises(RuntimeError):
        _ = ProxyServer("h", 1, FrameLog(Path("/dev/null"), P)).bound_port


# --- CLI -------------------------------------------------------------------------------------
def test_cli_help_and_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        cli.main(["--help"])
    assert stopped.value.code == 0
    assert "probe" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["--version"])


def test_cli_diff_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a, b = tmp_path / "a.bin", tmp_path / "b.bin"
    a.write_bytes(cm.default_config().image)
    edited = bytearray(cm.default_config().image)
    edited[cm.input_offset(0) + 132] = 0
    b.write_bytes(bytes(edited))
    assert cli.main(["probe", "diff-config", str(a), str(b)]) == 0
    assert "in0.gain" in capsys.readouterr().out


def test_cli_bad_profile(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text("[nope]\nx = 1\n")
    assert cli.main(["--profile", str(bad), "probe", "info"]) == 2
    assert "cannot load profile" in capsys.readouterr().err


def test_cli_probe_unreachable(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["probe", "--dsp", "127.0.0.1:1", "info"]) == 1
    assert "error" in capsys.readouterr().err


async def run_cli_in_thread(argv: list[str]) -> int:
    return await asyncio.to_thread(cli.main, argv)


async def test_cli_probe_against_simulator(
    sim: SimulatorServer, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = ["probe", "--dsp", f"127.0.0.1:{sim.bound_port}"]
    out = tmp_path / "dump.bin"
    assert await run_cli_in_thread([*base, "info"]) == 0
    assert await run_cli_in_thread([*base, "meters"]) == 0
    watch = [*base, "meters", "--watch", "--count", "2", "--interval", "0"]
    assert await run_cli_in_thread(watch) == 0
    assert await run_cli_in_thread([*base, "raw", "35", "04", "01"]) == 0
    dump = [*base, "dump-config", "-o", str(out)]
    assert await run_cli_in_thread(dump) == 0
    text = capsys.readouterr().out
    assert "Demo 4-way" in text
    assert f"wrote {cm.CONFIG_SIZE} bytes" in text
    assert out.read_bytes() == sim.device.config_blob
    prs = tmp_path / "live.prs"
    export = [*base, "export-preset", "-o", str(prs)]
    assert await run_cli_in_thread(export) == 0
    assert "wrote 'Demo 4-way' (1452 bytes)" in capsys.readouterr().out
    assert prs.read_bytes() == pf.encode_preset_file(
        out.read_bytes(), cm.LAYOUT_408, "DSP408 V0104P"
    )
    # A preset file compares with a dump: they differ in what the file leaves out only.
    assert await run_cli_in_thread(["probe", "diff-config", str(prs), str(out)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert all(line.endswith("marker") for line in lines) or lines == ["no difference"]


def test_serve_is_the_default_command() -> None:
    assert cli._with_default_command(["--dsp", "demo"]) == ["serve", "--dsp", "demo"]
    assert cli._with_default_command(["probe", "info"]) == ["probe", "info"]
    assert cli._with_default_command(["--version"]) == ["--version"]
    assert cli._with_default_command([]) == ["serve"]
    args = cli.build_parser().parse_args(["serve", "--dsp", "demo", "--log-level", "debug"])
    assert args.dsp == ["demo"]
    assert args.log_level == "debug"
    assert args.pin == "0000"


def test_options_replaced_by_dsp_say_what_to_use(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for argv, instead in [
        (["--demo"], "--dsp demo"),
        (["serve", "--dsp-host", "10.0.0.9"], "--dsp HOST"),
        (["--dsp-port=9000"], "--dsp HOST:PORT"),
    ]:
        with pytest.raises(SystemExit):
            cli.main(argv)
        assert instead in capsys.readouterr().err
    # probe and proxy too
    with pytest.raises(SystemExit):
        cli.main(["probe", "--dsp-host", "10.0.0.9", "info"])
    assert "--dsp HOST" in capsys.readouterr().err
    # probe and proxy talk to one real DSP
    for argv, message in [
        (["probe", "--dsp", "demo", "info"], "sim"),
        (["probe", "--dsp", "a=10.0.0.1 b=10.0.0.2", "info"], "one DSP"),
        (["proxy", "--log", "x.jsonl"], "--dsp is required"),
    ]:
        assert cli.main(argv) == 1
        assert message in capsys.readouterr().err
    # the old variables are named, unless TDSP_DSP is set
    monkeypatch.setenv("TDSP_HOST", "10.0.0.9")
    assert cli.main(["--port", "0"]) == 1
    assert "TDSP_HOST is no longer read: use TDSP_DSP=HOST" in capsys.readouterr().err


def test_options_read_tracks_dsp_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TDSP_PIN", "4321")
    monkeypatch.setenv("TDSP_COMMAND_TIMEOUT", "0.8")
    args = cli.build_parser().parse_args(["serve"])
    assert (args.pin, args.command_timeout) == ("4321", 0.8)
    # an option on the command line wins over its variable
    assert cli.build_parser().parse_args(["serve", "--pin", "1111"]).pin == "1111"


def test_old_variable_names_are_no_longer_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DSP408_PIN", "1234")
    monkeypatch.setenv("TRACKS_DSP_SIM_SCENARIO", "silent")
    assert cli.build_parser().parse_args(["serve"]).pin == "0000"
    assert sim_cli.build_parser().parse_args([]).scenario == "demo"


def test_simulator_reads_tdsp_sim_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TDSP_SIM_MODEL", "206")
    monkeypatch.setenv("TDSP_SIM_SCENARIO", "silent")
    args = sim_cli.build_parser().parse_args([])
    assert (args.model, args.scenario) == ("206", "silent")


def test_sim_command_runs_the_simulator_cli(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli.main(["sim", "--version"])
    assert capsys.readouterr().out.startswith("tracks-dsp-controller sim ")
    with pytest.raises(SystemExit):
        cli.main(["sim", "--model", "999"])  # the simulator's own parser: no "auto", no 999
    assert "tracks-dsp-controller sim: error" in capsys.readouterr().err
    # options of the main program before "sim" would be silently lost: refused
    with pytest.raises(SystemExit):
        cli.main(["--log-level", "debug", "sim"])
    assert "after 'sim'" in capsys.readouterr().err
