"""End to end: ``tracks-dsp-controller sim`` and ``tracks-dsp-controller`` run as two processes.

The simulator listens on TCP like a DSP 408; the app connects to it with ``--dsp``. The
tests then drive the app as the browser does (HTTP login, WebSocket) and check the effect on the
simulated DSP over TCP, as a second client of it.

Run with ``uv run pytest -m e2e`` (or ``make e2e``); excluded from the default run.
The programs default to ``python -m tracks_dsp_controller [sim]``; ``TDSP_E2E_SIM_CMD`` /
``TDSP_E2E_APP_CMD`` select other commands, e.g. the built executable (with ``sim`` for the
simulator): ``packaging/test_exe.sh`` does it. ``TDSP_E2E_LOG_DIR`` keeps the programs' output.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import re
import shlex
import socket
import ssl
import subprocess
import sys
import time
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
from websockets.asyncio.client import ClientConnection, connect

from tracks_dsp_controller.device.transport import DspConnection
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.profile import DEFAULT_PROFILE as P
from tracks_dsp_controller.protocol.profile import load_profile
from tracks_dsp_controller.simulator.storage import preset_file
from tracks_dsp_controller.tools import probe

pytestmark = pytest.mark.e2e

ROOT = Path(__file__).parents[2]
U08 = ROOT / "tests" / "fixtures" / "config" / "dsp408_u08.bin"
PIN = "2468"
STARTUP_S = 30.0
Message = dict[str, Any]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port: int = s.getsockname()[1]
        return port


def command(env: str, *default: str) -> list[str]:
    custom = os.environ.get(env)
    return (
        shlex.split(custom) if custom else [sys.executable, "-m", "tracks_dsp_controller", *default]
    )


@dataclass
class Stack:
    log_dir: Path
    state_dir: Path
    sim_port: int = field(default_factory=free_port)
    app_port: int = field(default_factory=free_port)
    https_port: int = field(default_factory=free_port)
    sim: subprocess.Popen[bytes] | None = None
    app: subprocess.Popen[bytes] | None = None
    starts: int = 0
    app_args: tuple[str, ...] = ()

    @property
    def tls_dir(self) -> Path:
        return self.state_dir.with_name("tls")

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.app_port}"

    def _spawn(self, name: str, argv: list[str]) -> subprocess.Popen[bytes]:
        self.starts += 1
        with (self.log_dir / f"{self.starts:02d}-{name}.log").open("wb") as log:
            # the child keeps its own copy of the file descriptor
            return subprocess.Popen(
                argv, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL
            )

    def start_sim(self) -> None:
        self.sim = self._spawn(
            "sim",
            [
                *command("TDSP_E2E_SIM_CMD", "sim"),
                "--host", "127.0.0.1", "--port", str(self.sim_port),
                "--state-dir", str(self.state_dir), "--fast", "--console", "off",
                # the tests read the DSP as a second client (a real 408 queues it)
                "--second-client", "accept",
                *(["--preset", f"8={U08}"] if self.starts == 0 else []),
            ],
        )  # fmt: skip

    def start_app(self) -> None:
        self.app = self._spawn(
            "tracks-dsp-controller",
            [
                *command("TDSP_E2E_APP_CMD"),
                "--dsp", f"127.0.0.1:{self.sim_port}",
                "--host", "127.0.0.1", "--port", str(self.app_port), "--pin", PIN,
                "--https", "--https-port", str(self.https_port), "--https-dir", str(self.tls_dir),
                "--meter-rate", "10", *self.app_args,
            ],
        )  # fmt: skip

    def stop_sim(self) -> None:
        _stop(self.sim)
        self.sim = None

    def stop(self) -> None:
        _stop(self.app)
        self.stop_sim()

    def health(self) -> Message | None:
        try:
            reply = httpx.get(f"{self.base_url}/api/health", timeout=2)
        except httpx.HTTPError:
            return None
        data: Message = reply.json()
        return data

    def wait_device(self, status: str, timeout: float = STARTUP_S) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for proc in (self.sim, self.app):
                if proc is not None and proc.poll() is not None:
                    raise AssertionError(f"{proc.args[:3]} exited with {proc.returncode}")
            health = self.health()
            if health is not None and health["device_status"] == status:
                return
            time.sleep(0.2)
        raise AssertionError(f"device not {status} after {timeout} s: {self.health()}")

    def login(self, name: str) -> str:
        reply = httpx.post(f"{self.base_url}/api/login", json={"pin": PIN, "name": name})
        reply.raise_for_status()
        return reply.cookies["tdsp_session"]


def _stop(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    if sys.platform == "win32":  # the standalone executable is two processes: stop both
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


@pytest.fixture(scope="module")
def stack(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Stack]:
    base = tmp_path_factory.mktemp("e2e")
    log_dir = Path(os.environ.get("TDSP_E2E_LOG_DIR") or base / "logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    s = Stack(log_dir=log_dir, state_dir=base / "sim-state")
    s.start_sim()
    s.start_app()  # in parallel: the app retries until the simulated DSP answers
    try:
        s.wait_device("online")
        yield s
    finally:
        s.stop()
        for log in sorted(log_dir.glob("*.log")):
            print(f"--- {log.name}\n{log.read_text(errors='replace')[-3000:]}")


# --- WebSocket helpers ------------------------------------------------------------------------
class Client:
    def __init__(self, ws: ClientConnection) -> None:
        self.ws = ws
        self.req = 0

    async def recv_until(self, match: Callable[[Message], bool], timeout: float = 10) -> Message:
        async with asyncio.timeout(timeout):
            while True:
                message: Message = json.loads(await self.ws.recv())
                if match(message):
                    return message

    async def request(self, message: Message) -> Message:
        self.req += 1
        req = self.req
        await self.ws.send(json.dumps({**message, "req": req}))
        return await self.recv_until(lambda m: m["type"] == "result" and m["req"] == req)


def ws_connect(stack: Stack, cookie: str) -> Any:
    return connect(
        f"ws://127.0.0.1:{stack.app_port}/ws",
        additional_headers={"Cookie": f"tdsp_session={cookie}", "Origin": stack.base_url},
    )


async def read_dsp_config(stack: Stack) -> cm.RawConfig:
    """Read the simulated DSP's live config directly, as a second TCP client of it."""
    async with DspConnection("127.0.0.1", stack.sim_port, P) as conn:
        await probe.read_info(conn)  # init sequence
        return cm.decode_config(await probe.read_config_blob(conn))


def is_type(kind: str) -> Callable[[Message], bool]:
    return lambda m: m["type"] == kind


def has_change(path: str) -> Callable[[Message], bool]:
    return lambda m: m["type"] == "patch" and any(c["path"] == path for c in m["changes"])


# --- tests ----------------------------------------------------------------------------------------
def test_health_and_login(stack: Stack) -> None:
    health = stack.health()
    assert health is not None
    assert health["device_status"] == "online"
    assert health["demo"] is False
    wrong = httpx.post(f"{stack.base_url}/api/login", json={"pin": "0000"})
    assert wrong.status_code == 401
    page = httpx.get(f"{stack.base_url}/")
    assert page.status_code == 200
    if "TDSP_E2E_APP_CMD" in os.environ:  # a built program has the UI inside, not the placeholder
        script = re.search(r'src="(/assets/[^"]+\.js)"', page.text)
        assert script, page.text
        reply = httpx.get(f"{stack.base_url}{script[1]}")
        assert "javascript" in reply.headers["content-type"]  # browsers refuse it otherwise


def test_usb_listing() -> None:
    """``usb`` only lists the devices: it shows that the USB library is there and loads."""
    out = subprocess.run(
        [*command("TDSP_E2E_APP_CMD"), "usb"], capture_output=True, text=True, timeout=STARTUP_S
    ).stdout
    assert "No DSP found on USB" in out or "--dsp usb:1" in out, out


async def test_state_mirrors_the_simulated_dsp(stack: Stack) -> None:
    async with ws_connect(stack, stack.login("Alice")) as ws:
        alice = Client(ws)
        hello = await alice.recv_until(is_type("hello"))
        assert hello["demo"] is False
        assert hello["name"] == "Alice"
        state = (await alice.recv_until(is_type("snapshot")))["state"]
        assert state["info"]["model"] == "DSP408"
        assert state["active_slot"] == 8
        assert state["preset_name"] == "Pas touché svp"
        assert state["outputs"][0]["linked"] == [4]
        meters = await alice.recv_until(lambda m: m["type"] == "meters" and m["levels"])
        assert len(meters["levels"]) == 12


async def test_write_and_fan_out(stack: Stack) -> None:
    async with (
        ws_connect(stack, stack.login("Alice")) as ws_a,
        ws_connect(stack, stack.login("Bob")) as ws_b,
    ):
        alice, bob = Client(ws_a), Client(ws_b)
        for client in (alice, bob):
            await client.recv_until(is_type("snapshot"))

        result = await alice.request({"type": "set", "path": "outputs.0.gain_db", "value": -6.0})
        assert result["ok"], result
        patch = await bob.recv_until(has_change("outputs.0.gain_db"))
        changes = {c["path"]: c["value"] for c in patch["changes"]}
        assert changes["outputs.0.gain_db"] == -6.0
        assert changes["outputs.4.gain_db"] == -6.0  # Out1 and Out5 are linked on U08
        dsp = await read_dsp_config(stack)
        assert dsp.outputs[0].gain == dsp.outputs[4].gain == 220  # -6 dB on the DSP

        invalid = await bob.request({"type": "set", "path": "outputs.9.gain_db", "value": 0})
        assert invalid["error"] == "invalid"


async def test_store_preset_is_kept_by_the_dsp(stack: Stack) -> None:
    async with ws_connect(stack, stack.login("Alice")) as ws:
        alice = Client(ws)
        await alice.recv_until(is_type("snapshot"))
        result = await alice.request({"type": "preset.store", "slot": 4, "name": "CI stored"})
        assert result["ok"], result
    stored = cm.decode_config(preset_file(stack.state_dir, 4).read_bytes())
    assert stored.preset_name == "CI stored"
    assert stored.outputs[0].gain == 220


async def test_dsp_restart_reconnects_and_keeps_presets(stack: Stack) -> None:
    async with ws_connect(stack, stack.login("Alice")) as ws:
        alice = Client(ws)
        await alice.recv_until(is_type("snapshot"))
        stack.stop_sim()  # the DSP goes away (power cycle)
        await alice.recv_until(lambda m: m["type"] == "device" and m["status"] != "online")
        result = await alice.request({"type": "set", "path": "inputs.0.gain_db", "value": -1.0})
        assert result["error"] == "device_offline"

        stack.start_sim()  # same port and state directory, no --preset this time
        # The app reconnects by itself, reads the config (snapshot), then reports online.
        state = (await alice.recv_until(is_type("snapshot"), 30))["state"]
        stack.wait_device("online")
        assert state["active_slot"] == 4
        assert state["preset_name"] == "CI stored"
        assert state["presets"][3]["name"] == "CI stored"
        assert state["presets"][7]["name"] == "Pas touché svp"
        assert (await alice.request({"type": "set", "path": "inputs.0.gain_db", "value": -1.0}))[
            "ok"
        ]


def test_https_with_the_generated_certificate(stack: Stack) -> None:
    trusted = ssl.create_default_context(cafile=stack.tls_dir / "self-signed-cert.pem")
    url = f"https://127.0.0.1:{stack.https_port}"
    with httpx.Client(base_url=url, verify=trusted) as client:
        assert client.post("/api/login", json={"pin": PIN}).status_code == 200
        assert client.get("/api/session").json()["authenticated"]
    assert httpx.get(f"{stack.base_url}/").status_code == 200  # http: served, not redirected


async def test_backup_of_the_stored_presets_and_restore(tmp_path: Path) -> None:
    s = Stack(log_dir=tmp_path, state_dir=tmp_path / "sim", app_args=("--experimental",))
    u08 = preset_file(s.state_dir, 8)
    s.start_sim()
    s.start_app()
    try:
        s.wait_device("online")
        # With the command line, as a second client of the simulated DSP.
        output = tmp_path / "backup.zip"
        done = subprocess.run(
            [*command("TDSP_E2E_APP_CMD"), "probe", "--dsp", f"127.0.0.1:{s.sim_port}",
             "backup-presets", "-o", str(output)],
            capture_output=True, timeout=60,
        )  # fmt: skip
        assert done.returncode == 0, done.stderr
        with zipfile.ZipFile(output) as archive:
            assert "U08 Pas touché svp.prs" in archive.namelist()
        async with ws_connect(s, s.login("Alice")) as ws:
            alice = Client(ws)
            await alice.recv_until(is_type("snapshot"))
            backup = await alice.request({"type": "presets.backup"})
            assert backup["ok"], backup
            data = base64.b64decode(backup["data"])
            with zipfile.ZipFile(io.BytesIO(data)) as a, zipfile.ZipFile(output) as b:
                assert a.read("U08 Pas touché svp.prs") == b.read("U08 Pas touché svp.prs")
            before = cm.decode_config(U08.read_bytes())
            assert (await alice.request({"type": "preset.store", "slot": 8, "name": "Oops"}))["ok"]
            restored = await alice.request(
                {"type": "presets.restore", "data": backup["data"], "slots": [8]}
            )
            assert restored["ok"], restored
            assert restored["notes"] == ["U08: name 'Pas touché svp' written as 'Pas touche svp'"]
        after = cm.decode_config(u08.read_bytes())
        assert (after.inputs, after.outputs) == (before.inputs, before.outputs)
    finally:
        s.stop()


async def test_two_dsps_from_one_server(tmp_path: Path) -> None:
    """A DSP 408 and a DSP 206 (two simulator processes) from one app with ``--dsp``."""
    log_dir = Path(os.environ.get("TDSP_E2E_LOG_DIR") or tmp_path) / "two-dsps"
    log_dir.mkdir(parents=True, exist_ok=True)
    ports = {"main": free_port(), "delay": free_port()}
    app_port = free_port()
    base_url = f"http://127.0.0.1:{app_port}"
    procs: list[subprocess.Popen[bytes]] = []

    def spawn(name: str, argv: list[str]) -> None:
        with (log_dir / f"{name}.log").open("wb") as log:
            procs.append(subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT,
                                          stdin=subprocess.DEVNULL))  # fmt: skip

    for name, model in (("main", "408"), ("delay", "206")):
        spawn(name, [
            *command("TDSP_E2E_SIM_CMD", "sim"), "--model", model,
            "--host", "127.0.0.1", "--port", str(ports[name]),
            "--state-dir", str(tmp_path / name), "--fast", "--console", "off",
            "--second-client", "accept",
        ])  # fmt: skip
    spawn("app", [
        *command("TDSP_E2E_APP_CMD"),
        "--dsp", f"main=127.0.0.1:{ports['main']}",
        "--dsp", f"delay=127.0.0.1:{ports['delay']}",
        "--host", "127.0.0.1", "--port", str(app_port), "--pin", PIN,
    ])  # fmt: skip
    try:
        deadline = time.monotonic() + STARTUP_S
        statuses: list[str] = []
        while time.monotonic() < deadline:
            assert all(p.poll() is None for p in procs), [p.returncode for p in procs]
            try:
                health = httpx.get(f"{base_url}/api/health", timeout=2).json()
                statuses = [d["status"] for d in health["devices"]]
            except httpx.HTTPError:
                pass
            if statuses == ["online", "online"]:
                break
            time.sleep(0.2)
        assert statuses == ["online", "online"]
        cookie = httpx.post(f"{base_url}/api/login", json={"pin": PIN}).cookies["tdsp_session"]
        headers = {"Cookie": f"tdsp_session={cookie}", "Origin": base_url}
        url = f"ws://127.0.0.1:{app_port}/ws?device=delay"
        async with connect(url, additional_headers=headers) as ws:
            client = Client(ws)
            hello = await client.recv_until(is_type("hello"))
            assert hello["device_id"] == "delay"
            assert hello["profile"]["output_count"] == 6
            overview = (await client.recv_until(is_type("devices")))["devices"]
            assert [(d["id"], d["model"]) for d in overview] == [
                ("main", "DSP408"),
                ("delay", "DSP206"),
            ]
            await client.recv_until(is_type("snapshot"))
            result = await client.request({"type": "set", "path": "outputs.5.mute", "value": True})
            assert result["ok"], result
        profile_206 = load_profile(model="206")
        async with DspConnection("127.0.0.1", ports["delay"], profile_206) as conn:
            await probe.read_info(conn)
            blob = await probe.read_config_blob(conn)
        assert cm.decode_config(blob, cm.layout_for(profile_206)).outputs[5].mute
    finally:
        for proc in procs:
            _stop(proc)


async def test_dsps_locked_with_a_code(tmp_path: Path) -> None:
    """Two simulated DSPs locked with a code (``sim --device-code``): the app gets one code
    from ``TDSP_DSP`` (``#CODE``), the other one from a client (``device.unlock``)."""
    log_dir = Path(os.environ.get("TDSP_E2E_LOG_DIR") or tmp_path) / "locked"
    log_dir.mkdir(parents=True, exist_ok=True)
    ports = {"main": free_port(), "delay": free_port()}
    app_port = free_port()
    base_url = f"http://127.0.0.1:{app_port}"
    procs: list[subprocess.Popen[bytes]] = []

    def spawn(name: str, argv: list[str], env: dict[str, str] | None = None) -> None:
        with (log_dir / f"{name}.log").open("wb") as log:
            procs.append(subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT,
                                          stdin=subprocess.DEVNULL,
                                          env={**os.environ, **(env or {})}))  # fmt: skip

    for name in ports:
        spawn(name, [
            *command("TDSP_E2E_SIM_CMD", "sim"), "--device-code", "A1BA",
            "--host", "127.0.0.1", "--port", str(ports[name]),
            "--state-dir", str(tmp_path / name), "--fast", "--console", "off",
            "--second-client", "accept",
        ])  # fmt: skip
    dsps = f"main=127.0.0.1:{ports['main']}#a1ba delay=127.0.0.1:{ports['delay']}"
    spawn("app", [
        *command("TDSP_E2E_APP_CMD"),
        "--host", "127.0.0.1", "--port", str(app_port), "--pin", PIN,
    ], env={"TDSP_DSP": dsps})  # fmt: skip

    def statuses() -> list[str]:
        try:
            health = httpx.get(f"{base_url}/api/health", timeout=2).json()
        except httpx.HTTPError:
            return []
        return [d["status"] for d in health["devices"]]

    try:
        deadline = time.monotonic() + STARTUP_S
        while time.monotonic() < deadline and statuses() != ["online", "locked"]:
            assert all(p.poll() is None for p in procs), [p.returncode for p in procs]
            time.sleep(0.2)
        assert statuses() == ["online", "locked"]
        cookie = httpx.post(f"{base_url}/api/login", json={"pin": PIN}).cookies["tdsp_session"]
        headers = {"Cookie": f"tdsp_session={cookie}", "Origin": base_url}
        url = f"ws://127.0.0.1:{app_port}/ws?device=delay"
        async with connect(url, additional_headers=headers) as ws:
            client = Client(ws)
            assert (await client.recv_until(is_type("device")))["status"] == "locked"
            wrong = await client.request({"type": "device.unlock", "code": "1234"})
            assert wrong["error"] == "wrong_code"
            result = await client.request({"type": "device.unlock", "code": "A1BA"})
            assert result["ok"], result  # answered once the DSP is online
        assert statuses() == ["online", "online"]
    finally:
        for proc in procs:
            _stop(proc)
