"""Command-line entry point (``tracks-dsp-controller``).

``serve`` (the default) runs the web application; ``sim`` runs a simulated DSP on the network
(``simulator/cli.py``, also installed as ``tracks-dsp-sim``); ``usb`` lists the DSPs on USB;
``probe`` and ``proxy`` are developer tools. Every option can also come from a ``TDSP_<NAME>``
environment variable.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import os
import ssl
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from tracks_dsp_controller import __version__
from tracks_dsp_controller.envvars import Env
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.profile import (
    MODELS,
    ProtocolProfile,
    detect_model,
    load_profile,
)
from tracks_dsp_controller.server.settings import DspSpec, parse_dsps

ENV = Env("TDSP_")
_env = ENV.get
_env_float = ENV.float
_env_flag = ENV.flag


def _common(suppress: bool) -> argparse.ArgumentParser:
    """Global options, accepted before or after the sub-command."""
    common = argparse.ArgumentParser(add_help=False)
    default = argparse.SUPPRESS if suppress else None
    common.add_argument(
        "--log-level",
        default=default or _env("LOG_LEVEL", "info"),
        choices=["debug", "info", "warning", "error"],
    )
    common.add_argument(
        "--profile",
        type=Path,
        default=default or _env("PROFILE"),
        help="protocol profile TOML overriding the built-in profile of the model",
    )
    common.add_argument(
        "--model",
        choices=["auto", *MODELS],
        default=default or _env("MODEL", "auto"),
        help="DSP model: auto (default: detected from the device's identity), 408, 206 or 204; "
        "with serve, the default of every --dsp",
    )
    env_id = _env("DEVICE_ID")
    common.add_argument(
        "--device-id",
        type=_device_id,
        default=default or (int(env_id) if env_id else None),
        help="the ID number set on the DSP (1-250); default: searched for; with serve, the "
        "default of every --dsp",
    )
    return common


def _device_id(text: str) -> int:
    value = int(text)
    if not 1 <= value <= 250:
        raise argparse.ArgumentTypeError("the device ID is 1-250")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracks-dsp-controller",
        description="Multi-client web controller for the t.racks DSP 408 (and DSP 206, 204).",
        parents=[_common(suppress=False)],
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    common = _common(suppress=True)

    # serve (default)
    serve = sub.add_parser("serve", parents=[common], help="run the web application (default)")
    serve.add_argument(
        "--dsp",
        action="append",
        metavar="[NAME=][MODEL@]HOST[:PORT][/ID][#CODE]",
        default=None,  # TDSP_DSP (read in _serve: --dsp replaces it, not adds to it)
        help="a DSP to control (repeat it for several; without it, add the DSPs in the app), "
        "e.g. --dsp 192.168.1.50, "
        "or --dsp main=192.168.1.50 --dsp delay=206@192.168.1.51:9761/2. "
        "HOST 'usb' controls a DSP on USB (usb: the first one, usb:N: the Nth one listed by "
        "the usb command, usb:PATH). "
        "HOST 'demo' runs a simulated DSP inside this process (--dsp demo, --dsp 206@demo). "
        "#CODE is the code of a DSP locked with one (4 digits or letters A-Z), e.g. "
        "--dsp 192.168.1.50#A1BA; without it, the app asks for the code. A command line can be "
        "read by other users: prefer the TDSP_DSP variable for it",
    )
    serve.add_argument("--host", default=_env("LISTEN_HOST", "0.0.0.0"), help="listen address")
    serve.add_argument(
        "--port",
        type=int,
        default=int(_env("LISTEN_PORT") or 8080),
        help="port of the web UI over HTTP (default 8080)",
    )
    serve.add_argument("--pin", default=_env("PIN", "0000"), help="access code (default 0000)")
    serve.add_argument(
        "--view-pin",
        default=_env("VIEW_PIN"),
        help="a second access code that opens read-only sessions: everything is shown, "
        "nothing can be changed (default: a random 6-digit code, new at each start, printed "
        "and shown in Settings; off: no read-only access)",
    )
    serve.add_argument(
        "--meter-rate",
        type=float,
        default=_env_float("METER_RATE", 5.0),
        help="meter refresh rate in Hz, 1-10 (default 5)",
    )
    serve.add_argument(
        "--resync-interval",
        type=float,
        default=_env_float("RESYNC_INTERVAL", 0),
        help="re-read the DSP config every N seconds (0 = off)",
    )
    serve.add_argument(
        "--command-timeout",
        type=float,
        default=float(_env("COMMAND_TIMEOUT") or 0) or None,
        help="floor of the adaptive command timeout in s (default 0.5; it grows on a slow link)",
    )
    serve.add_argument(
        "--experimental",
        action="store_true",
        default=_env_flag("EXPERIMENTAL"),
        help="allow parameters not yet verified on a DSP 408 (the 206 and 204 use the same list)",
    )
    tls = serve.add_argument_group(
        "HTTPS",
        "With --https, the web UI is also served over HTTPS, with your certificate or a "
        "self-signed one (generated, kept in --https-dir, renewed when needed: browsers ask to "
        "accept it).",
    )
    tls.add_argument(
        "--https",
        action="store_true",
        default=_env_flag("HTTPS"),
        help="serve the web UI over HTTPS too (default: HTTP only)",
    )
    tls.add_argument(
        "--https-port",
        type=int,
        default=int(_env("HTTPS_PORT") or 8083),
        help="port of the web UI over HTTPS (default 8083)",
    )
    tls.add_argument("--https-cert", default=_env("HTTPS_CERT"), help="your certificate (PEM)")
    tls.add_argument("--https-key", default=_env("HTTPS_KEY"), help="its private key (PEM)")
    tls.add_argument(
        "--https-names",
        default=_env("HTTPS_NAMES", ""),
        help="extra names or addresses for the self-signed certificate, comma-separated "
        "(e.g. this host's address when running in Docker)",
    )
    tls.add_argument(
        "--https-dir",
        type=Path,
        default=_env("HTTPS_DIR"),
        help="where the self-signed certificate is kept (default: the user's data directory)",
    )
    serve.add_argument(
        "--demo-scenario",
        default=_env("DEMO_SCENARIO", "demo"),
        help="presets and signals of the simulated (--dsp demo) DSPs "
        "(demo, silent, clipping, stress)",
    )

    # probe
    probe = sub.add_parser("probe", parents=[common], help="query a DSP or the simulator directly")
    probe.add_argument(
        "--dsp",
        metavar="[MODEL@]HOST[:PORT][/ID][#CODE]",
        help="the DSP to query, as for serve, usb included "
        "(default: TDSP_DSP, else 127.0.0.1, the simulator)",
    )
    probe.add_argument("--timeout", type=float, help="response timeout in seconds")
    actions = probe.add_subparsers(dest="action", metavar="ACTION", required=True)
    actions.add_parser("info", help="identity, status, active preset, preset names")
    meters = actions.add_parser("meters", help="raw meter frame with both decodings")
    meters.add_argument("--watch", action="store_true")
    meters.add_argument("--interval", type=float, default=0.5)
    meters.add_argument("--count", type=int, help="stop after N frames (with --watch)")
    dump = actions.add_parser("dump-config", help="read the live config blob to a file")
    dump.add_argument("-o", "--output", type=Path, required=True)
    export = actions.add_parser(
        "export-preset", help="read the live setup to a preset file (.prs) for the editor"
    )
    export.add_argument("-o", "--output", type=Path, required=True)
    stored = actions.add_parser(
        "backup-presets",
        help="read every stored preset to a backup file (.zip), without recalling them "
        "(read-only; not verified on a real DSP yet)",
    )
    stored.add_argument("-o", "--output", type=Path, required=True)
    diff = actions.add_parser(
        "diff-config", help="compare two config dumps or preset files (.prs) (offline)"
    )
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    raw = actions.add_parser("raw", help="send a raw payload, e.g. '34 04 18 01'")
    raw.add_argument("payload", nargs="+")
    raw.add_argument(
        "--no-init", action="store_true", help="skip the init sequence sent before the frame"
    )

    # proxy
    proxy = sub.add_parser(
        "proxy", parents=[common], help="log every frame between a client and the DSP"
    )
    proxy.add_argument(
        "--dsp",
        metavar="HOST[:PORT]",
        help="the DSP the frames go to, as for serve (required, or TDSP_DSP)",
    )
    proxy.add_argument("--listen", default="0.0.0.0:9761", help="HOST:PORT to listen on")
    proxy.add_argument("--log", type=Path, required=True, help="JSONL frame log file")

    # usb
    sub.add_parser("usb", parents=[common], help="list the DSPs connected over USB")

    # sim: only listed here; main() hands everything after "sim" to the simulator's own parser
    sim = sub.add_parser(
        "sim",
        add_help=False,
        help="run a simulated DSP on the network, to test without a device (sim --help)",
    )
    sim.add_argument("sim_args", nargs=argparse.REMAINDER)
    return parser


# --- commands ---
def _tls_context(args: argparse.Namespace) -> ssl.SSLContext:
    """--https: the certificate given, else the self-signed one."""
    from tracks_dsp_controller.server import tls

    if bool(args.https_cert) != bool(args.https_key):
        raise ValueError("--https-cert and --https-key go together")
    if args.https_cert:
        return tls.server_context(tls.TlsFiles(Path(args.https_cert), Path(args.https_key)))
    names = tls.local_names(args.host) + tls.parse_names(args.https_names)
    return tls.server_context(tls.self_signed(Path(args.https_dir or tls.default_dir()), names))


async def _serve(args: argparse.Namespace, profile: ProtocolProfile) -> int:
    import uvicorn

    from tracks_dsp_controller.server import addresses
    from tracks_dsp_controller.server.app import create_app
    from tracks_dsp_controller.server.listener import HttpAndHttpsServer
    from tracks_dsp_controller.server.settings import ServerConfig, parse_dsps, view_pin_for

    _check_removed_variables(args)
    _check_tls_variables()
    if not args.https and (args.https_cert or args.https_key):
        raise ValueError("HTTPS is only on with --https (TDSP_HTTPS=true): add it")
    view_pin, generated = view_pin_for(args.view_pin, args.pin)
    config = ServerConfig(
        dsps=parse_dsps(
            args.dsp or [_env("DSP") or ""],
            device_id=getattr(args, "device_id", None),
            model=args.model,
        ),
        host=args.host,
        port=args.port,
        https=args.https,
        https_port=args.https_port,
        pin=args.pin,
        view_pin=view_pin,
        view_pin_generated=generated,
        meter_rate_hz=args.meter_rate,
        resync_interval_s=args.resync_interval,
        command_timeout_s=args.command_timeout,
        experimental=args.experimental,
        demo_scenario=args.demo_scenario,
    )
    context = _tls_context(args) if args.https else None
    app = create_app(config, profile, profile_for=lambda key: load_profile(args.profile, key))
    target = (
        ", ".join(f"{spec.name}={spec.target}" for spec in config.dsps)
        or "no DSP yet (add it in the app, or start with --dsp)"
    )
    served = {"http": config.port} | ({"https": config.https_port} if config.https else {})
    urls = ", ".join(f"{scheme}://{config.host}:{port}" for scheme, port in served.items())
    print(f"tracks-dsp-controller {__version__}: {urls} -> {target}", flush=True)
    for scheme, port in served.items():
        print(addresses.open_line(scheme, config.host, port), flush=True)
    if config.view_pin is None:
        print("read-only access: off", flush=True)
    else:
        how = "generated, new at each start; --view-pin sets it" if generated else "--view-pin"
        print(f"view code (read-only access): {config.view_pin} ({how})", flush=True)
    uv_config = uvicorn.Config(
        app,
        host=config.host,
        port=config.port,
        log_level=args.log_level,
        access_log=False,
        ws_ping_interval=20,
    )
    server = (
        HttpAndHttpsServer(uv_config, context, config.https_port)
        if context
        else uvicorn.Server(uv_config)
    )

    def request_exit() -> None:  # "Disconnect from DSP and shutdown" in the UI
        server.should_exit = True

    app.state.ctx.hub.request_exit = request_exit
    await server.serve()
    return 0


async def _probe(args: argparse.Namespace, profile: ProtocolProfile) -> int:
    from tracks_dsp_controller.device.transport import connection_for
    from tracks_dsp_controller.protocol import preset_file
    from tracks_dsp_controller.tools import probe

    if args.action == "diff-config":
        before, after = args.before.read_bytes(), args.after.read_bytes()
        if args.model == "auto":  # offline: the file tells the model
            profile = load_profile(args.profile, probe.file_model(before))
        layout = cm.layout_for(profile)
        before, after = probe.as_blob(before, layout), probe.as_blob(after, layout)
        print(probe.format_diff(before, after, layout))
        return 0
    # --timeout: the adaptive timeout's floor (the ceiling follows if it is lower)
    timeout: dict[str, Any] = {}
    if args.timeout:
        ceiling = max(args.timeout, profile.command_timeout_max_s)
        timeout = {"timing": {"command_timeout_s": args.timeout, "command_timeout_max_s": ceiling}}
    profile = profile.with_overrides(timeout)
    device_id = getattr(args, "device_id", None)
    if device_id is not None:
        profile = replace(profile, host_dst=device_id)
    spec = args.dsp_spec
    async with connection_for(spec.host, spec.port, profile) as conn:
        if args.model == "auto" and args.action != "raw":
            identity = await probe.read_identity(conn, scan=device_id is None)
            key = detect_model(identity)
            if key is None:
                raise ValueError(f"unknown device {identity!r}: use --model 408|206|204")
            address = conn.profile.host_dst
            profile = replace(
                load_profile(args.profile, key).with_overrides(timeout), host_dst=address
            )
            conn.profile = profile
        summary = None
        if args.action != "info" and not getattr(args, "no_init", False):
            # The 408 serves config pages and meters only after the init sequence.
            summary = await probe.read_info(conn, spec.code)
        if args.action == "info":
            print(probe.format_info(await probe.read_info(conn, spec.code)))
        elif args.action == "meters":
            if args.watch:
                await probe.watch_meters(conn, args.interval, args.count)
            else:
                print(probe.format_meters(await probe.read_meters(conn), profile))
        elif args.action == "dump-config":
            blob = await probe.read_config_blob(conn)
            args.output.write_bytes(blob)
            print(f"wrote {len(blob)} bytes to {args.output}")
        elif args.action == "export-preset":
            blob = await probe.read_config_blob(conn)
            identity = summary.identity if summary else profile.model
            data = preset_file.encode_preset_file(blob, cm.layout_for(profile), identity)
            args.output.write_bytes(data)
            name = preset_file.preset_name(blob)
            print(f"wrote {name!r} ({len(data)} bytes) to {args.output}")
        elif args.action == "backup-presets":
            identity = summary.identity if summary else profile.model
            data, lines = await probe.backup_presets(conn, identity)
            args.output.write_bytes(data)
            print("\n".join(lines))
            print(f"wrote {len(data)} bytes to {args.output}")
        elif args.action == "raw":
            payload = bytes.fromhex("".join(args.payload))
            print(await probe.send_raw(conn, payload))
    return 0


async def _proxy(args: argparse.Namespace, profile: ProtocolProfile) -> int:
    from tracks_dsp_controller.framelog import FrameLog
    from tracks_dsp_controller.tools.proxy import ProxyServer

    spec = args.dsp_spec
    if spec.usb:
        raise ValueError("proxy relays a DSP on the network, not on USB")
    host, _, port = args.listen.rpartition(":")
    frame_log = FrameLog(args.log, profile)
    proxy = ProxyServer(
        spec.host,
        spec.port,
        frame_log,
        listen_host=host or "0.0.0.0",
        listen_port=int(port),
    )
    await proxy.start()
    print(
        f"Proxy listening on {host or '0.0.0.0'}:{proxy.bound_port} -> "
        f"{spec.target}, logging to {args.log}",
        flush=True,
    )
    try:
        await proxy.serve_forever()
    finally:
        await proxy.stop()
        frame_log.close()
    return 0


async def _usb(args: argparse.Namespace, profile: ProtocolProfile) -> int:
    from tracks_dsp_controller.device import usb

    devices = await asyncio.to_thread(usb.list_devices)
    if not devices:
        print("No DSP found on USB (VID 0168, PID 0821).")
        return 1
    for number, device in enumerate(devices, 1):
        about = " ".join(part for part in (device.product, device.serial) if part)
        print(f"--dsp usb:{number}  {device.path}" + (f"  ({about})" if about else ""))
    if usb.LINUX and not all(os.access(d.path, os.R_OK | os.W_OK) for d in devices):
        print(f"\nThis user cannot open every one: {usb.UDEV_HINT}")
    return 0


COMMANDS = {"serve": _serve, "probe": _probe, "proxy": _proxy, "usb": _usb}
# Options and variables replaced by --dsp (0.10) and --https (0.18): what to use instead.
REMOVED_OPTIONS = {
    "--dsp-host": "--dsp HOST",
    "--dsp-port": "--dsp HOST:PORT",
    "--demo": "--dsp demo",
    "--tls-self-signed": "--https",
    **{f"--tls-{name}": f"--https-{name}" for name in ("cert", "key", "names", "dir")},
}
REMOVED_VARIABLES = {
    "TDSP_HOST": "TDSP_DSP=HOST",
    "TDSP_PORT": "TDSP_DSP=HOST:PORT",
    "TDSP_DEMO": "TDSP_DSP=demo",
}


def _removed_options(argv: list[str]) -> str | None:
    """The message for an option that was replaced (None when there is none)."""
    for arg in argv:
        option = arg.partition("=")[0]
        if option in REMOVED_OPTIONS:
            return f"{option} was replaced: use {REMOVED_OPTIONS[option]}"
    return None


def _check_removed_variables(args: argparse.Namespace) -> None:
    """Without --dsp or TDSP_DSP, name an old variable that is set (rather than ignore it)."""
    if args.dsp or _env("DSP"):
        return
    for name, instead in REMOVED_VARIABLES.items():
        if _env(name.removeprefix("TDSP_")):
            raise ValueError(f"{name} is no longer read: use {instead}")


def _check_tls_variables() -> None:
    """Name an old TDSP_TLS_* variable that is set: ignored, HTTPS would silently be off, or on
    with another certificate."""
    if _env_flag("TLS_SELF_SIGNED"):
        raise ValueError("TDSP_TLS_SELF_SIGNED is no longer read: use TDSP_HTTPS=true")
    for name in ("CERT", "KEY", "NAMES", "DIR"):
        if _env(f"TLS_{name}"):
            raise ValueError(f"TDSP_TLS_{name} is no longer read: use TDSP_HTTPS_{name}")


def _one_dsp(args: argparse.Namespace, default: str | None) -> DspSpec:
    """The DSP of probe and proxy: --dsp, else TDSP_DSP, else ``default``; a real one."""
    _check_removed_variables(args)
    text = args.dsp or _env("DSP") or default
    if not text:
        raise ValueError("--dsp is required: the DSP's address")
    specs = parse_dsps([text], device_id=getattr(args, "device_id", None), model=args.model)
    if len(specs) != 1:
        raise ValueError(f"{args.command} talks to one DSP: pick it with --dsp")
    if specs[0].demo:
        raise ValueError(
            f"{args.command} talks to a real DSP: for a simulated one, run "
            "'tracks-dsp-controller sim' and give --dsp 127.0.0.1"
        )
    return specs[0]


SIM_COMMAND = "sim"


def _with_default_command(argv: Sequence[str]) -> list[str]:
    """``tracks-dsp-controller --dsp X`` means ``tracks-dsp-controller serve --dsp X``, and
    ``tracks-dsp-controller`` alone ``serve`` (without a DSP, or with those of ``TDSP_DSP``).

    A command name right after an option is that option's value (``--dsp usb``), not the
    command: the options before a command all take a value."""
    args = list(argv)
    if any(a in ("-h", "--help", "--version") for a in args):
        return args
    for i, arg in enumerate(args):
        if arg in (*COMMANDS, SIM_COMMAND) and (i == 0 or not args[i - 1].startswith("-")):
            return args
    return ["serve", *args]


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == [SIM_COMMAND]:
        from tracks_dsp_controller.simulator import cli as sim_cli

        return sim_cli.main(argv[1:], prog=f"tracks-dsp-controller {SIM_COMMAND}")
    parser = build_parser()
    argv = _with_default_command(argv)
    if removed := _removed_options(argv):
        parser.error(removed)
    args = parser.parse_args(argv)
    if args.command == SIM_COMMAND:  # options before "sim" would belong to the wrong program
        parser.error(f"put the simulator's options after '{SIM_COMMAND}', e.g. sim --model 206")
    logging.basicConfig(
        level=args.log_level.upper(),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    if args.command in ("probe", "proxy") and getattr(args, "action", None) != "diff-config":
        try:  # MODEL@ and /ID of --dsp override --model and --device-id
            args.dsp_spec = _one_dsp(args, "127.0.0.1" if args.command == "probe" else None)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        args.model, args.device_id = args.dsp_spec.model, args.dsp_spec.device_id
    try:
        profile = load_profile(args.profile, "408" if args.model == "auto" else args.model)
    except (OSError, ValueError) as exc:
        print(f"error: cannot load profile: {exc}", file=sys.stderr)
        return 2
    try:
        with contextlib.suppress(KeyboardInterrupt):
            return asyncio.run(COMMANDS[args.command](args, profile))
        return 130
    except (ConnectionError, TimeoutError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
