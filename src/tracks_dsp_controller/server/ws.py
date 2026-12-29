"""WebSocket hub: fan-out of state, meters and device status; request handling.

Each WebSocket controls one DSP (``/ws?device=NAME``): it gets that DSP's state, meters and
status, and the status of every DSP (``devices``). Clients and the screen lock belong to the
server.

A server may have no DSP (started without ``--dsp``, or the last one was removed): its clients
then have none (``hello.device_id`` is null) and get the first one added, on the same socket.

Each client has a bounded outgoing queue drained by its own task, so a slow client never
blocks the others. Meter frames are dropped for a client whose queue is full; any other
overflow closes that client, which reconnects and gets a fresh snapshot.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import contextlib
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeGuard

from fastapi import WebSocket, WebSocketDisconnect

from tracks_dsp_controller import __version__
from tracks_dsp_controller.aio import cancel_and_wait
from tracks_dsp_controller.device.pipeline import CommandTimeoutError, PipelineClosedError
from tracks_dsp_controller.device.session import (
    DeviceUnavailableError,
    ImportInterruptedError,
    NotLockedError,
    PresetBusyError,
    PresetChangedError,
    PresetMemoryError,
    RestoreInterruptedError,
)
from tracks_dsp_controller.protocol import codecs as c
from tracks_dsp_controller.protocol.meters import MeterReading
from tracks_dsp_controller.protocol.profile import ProtocolProfile
from tracks_dsp_controller.server.auth import (
    AuthManager,
    ClientSession,
    LoginError,
    RateLimitedError,
)
from tracks_dsp_controller.server.devices import (
    Device,
    DeviceExistsError,
    DeviceManager,
    NameTakenError,
)
from tracks_dsp_controller.server.mute import MuteAll
from tracks_dsp_controller.server.settings import ServerConfig, parse_client_dsp
from tracks_dsp_controller.state.counters import WINDOW_DEFAULT_S
from tracks_dsp_controller.state.registry import HARDWARE_VERIFIED, ParamError, is_verified
from tracks_dsp_controller.state.store import Patch, Snapshot, StoreEvent

log = logging.getLogger(__name__)

QUEUE_SIZE = 256
SHUTDOWN_FLUSH_S = 0.3  # lets the clients get the "shutdown" message before the server stops
REMOVED_FLUSH_S = 0.3  # lets the clients of a removed DSP switch by themselves
COUNTERS_INTERVAL_S = 1.0  # the counters go out once per second at most, while they change
REMOVED_CLOSE_CODE = 4404  # the DSP of this socket was removed: reconnect to get another
# Accepted while the session's screen is locked.
SCREEN_LOCK_TYPES = {"screen.lock", "screen.unlock"}
# What a read-only session (opened with the view code) may send: nothing that changes anything,
# on the DSP or on the server.
READ_ONLY_TYPES = {"changes", "preset.export", "screen.lock", "screen.unlock"}
# Requests handled in their own task, so that the client's next messages are read meanwhile.
BACKGROUND_TYPES = {
    "set",
    "preset.recall",
    "preset.store",
    "preset.import",
    "preset.export",
    "presets.backup",
    "presets.check",
    "presets.restore",
    "import.undo",
    "mute_all.restore",
    "link.set",
    "resync",
    "device.unlock",  # a whole connection and init sequence (seconds, more on a wrong code)
    "device.remove",  # closes the connection to the DSP
}
# Requests about the DSP of the client's socket: refused when it has none.
DEVICE_TYPES = {
    "set",
    "preset.recall",
    "preset.store",
    "preset.import",
    "preset.export",
    "presets.backup",
    "presets.check",
    "presets.restore",
    "import.undo",
    "import.keep",
    "changes",
    "counters.reset",
    "link.set",
    "settings.set",
    "device.unlock",
    "resync",
}
PRESET_FILE_MAX_BYTES = 16 * 1024  # a DSP 408 preset file is 1452 bytes
BACKUP_MAX_BYTES = 256 * 1024  # 20 of them, before compression, are 29 kB
# State paths shown in the overview of every DSP (the `devices` message).
OVERVIEW_PATHS = {"active_slot", "preset_name", "modified"}


class RequestError(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message or code


# Value ranges for the UI's controls (the server still clamps everything it receives).
LIMITS: dict[str, Any] = {
    "gain_db": [c.GAIN_MIN_DB, c.GAIN_MAX_DB],
    "eq_gain_db": [c.EQ_GAIN_MIN_DB, c.EQ_GAIN_MAX_DB],
    "attack_ms": list(c.ATTACK_RANGE_MS),
    "release_ms": list(c.RELEASE_RANGE_MS),
    "gate_release_ms": list(c.GATE_RELEASE_RANGE_MS),
    "hold_ms": list(c.HOLD_RANGE_MS),
    "threshold_db": [c.THRESHOLD_MIN_DB, c.DYNAMICS_THRESHOLD_MAX_DB],
    "gate_threshold_db": [c.THRESHOLD_MIN_DB, c.GATE_THRESHOLD_MAX_DB],
    "knee_db": [0, c.KNEE_MAX_DB],
    "channel_name_length": c.CHANNEL_NAME_LENGTH,
    "preset_name_length": c.PRESET_NAME_LENGTH,
    "speed_of_sound_m_s": c.SPEED_OF_SOUND_M_S,
}


@dataclass(eq=False)
class Client:
    session: ClientSession
    websocket: WebSocket
    device: Device | None  # the DSP this socket controls (None: the server has none)
    queue: asyncio.Queue[dict[str, Any]] = field(
        default_factory=lambda: asyncio.Queue(maxsize=QUEUE_SIZE)
    )
    sender: asyncio.Task[None] | None = None
    # Requests still waiting for the device (strong references: the loop only keeps weak ones).
    writes: set[asyncio.Task[None]] = field(default_factory=set)

    @property
    def id(self) -> str:
        return self.session.client_id


class Hub:
    def __init__(
        self,
        config: ServerConfig,
        profile: ProtocolProfile,
        devices: DeviceManager,
        auth: AuthManager,
    ) -> None:
        self.config = config
        self.profile = profile  # told to the clients while there is no DSP
        self.devices = devices
        self.auth = auth
        self.clients: set[Client] = set()
        # Stops the server process (set by the CLI: uvicorn's should_exit).
        self.request_exit: Callable[[], None] | None = None
        self._meter_seq: dict[str, int] = {}
        # The last counters sent, per DSP, and when (monotonic).
        self._counters_told: dict[str, tuple[float, dict[str, Any]]] = {}
        self._watches: dict[str, list[Callable[[], None]]] = {}  # to stop watching, per DSP
        self._closing: set[asyncio.Task[None]] = set()  # sockets of removed DSPs (strong refs)
        self.mute_all = MuteAll(devices, self.broadcast)
        for device in devices:
            self._watch(device)

    def _watch(self, device: Device) -> None:
        self._watches[device.id] = [
            device.store.subscribe(lambda event: self._on_store(device, event)),
            device.session.on_meters(lambda reading: self._on_meters(device, reading)),
            device.session.on_status(lambda status, error: self._on_status(device)),
            device.session.on_profile(lambda profile: self._on_profile(device)),
        ]

    def _unwatch(self, device: Device) -> None:
        for stop in self._watches.pop(device.id, []):
            stop()
        self._meter_seq.pop(device.id, None)
        self._counters_told.pop(device.id, None)

    # --- outgoing ---------------------------------------------------------------------------------
    def _send(self, client: Client, message: dict[str, Any], *, droppable: bool = False) -> None:
        try:
            client.queue.put_nowait(message)
        except asyncio.QueueFull:
            if droppable:
                return
            log.warning("client %s is too slow, closing it", client.id)
            if client.sender is not None:
                client.sender.cancel()

    def broadcast(
        self, message: dict[str, Any], *, droppable: bool = False, device: Device | None = None
    ) -> None:
        """Send to every client, or to those of ``device`` only."""
        for client in list(self.clients):
            if device is None or client.device is device:
                self._send(client, message, droppable=droppable)

    def _on_store(self, device: Device, event: StoreEvent) -> None:
        if isinstance(event, Snapshot):
            self.broadcast({"type": "snapshot", "rev": event.rev, "state": event.state},
                           device=device)  # fmt: skip
            self.broadcast(self.devices_message())
        elif isinstance(event, Patch):
            changes = [{"path": path, "value": value} for path, value in event.changes]
            self.broadcast(
                {"type": "patch", "rev": event.rev, "changes": changes, "origin": event.origin},
                device=device,
            )
            if any(path in OVERVIEW_PATHS for path, _ in event.changes):
                self.broadcast(self.devices_message())
        self.mute_all.on_store(device, event)

    def _on_meters(self, device: Device, reading: MeterReading | None) -> None:
        seq = self._meter_seq[device.id] = self._meter_seq.get(device.id, 0) + 1
        message: dict[str, Any] = {"type": "meters", "seq": seq}
        if reading is None:
            message["levels"] = None
        else:
            message.update(
                levels=[None if lv is None else round(lv, 1) for lv in reading.levels_db],
                clip=list(reading.clip),
                limit=None if reading.limit is None else list(reading.limit),
                comp=None if reading.comp is None else list(reading.comp),
                input_clip=reading.input_clip_flag,
            )
        self.broadcast(message, droppable=True, device=device)
        if reading is not None:
            device.counters.add(reading)
        told = self._counters_told.get(device.id)
        if told is None or time.monotonic() - told[0] >= COUNTERS_INTERVAL_S:
            self._tell_counters(device)

    def counters_message(self, device: Device) -> dict[str, Any]:
        return {"type": "counters", **device.counters.as_dict()}

    def _tell_counters(self, device: Device) -> None:
        message = self.counters_message(device)
        told = self._counters_told.get(device.id)
        self._counters_told[device.id] = (time.monotonic(), message)
        if told is None or told[1] != message:
            # Whole each time, so a slow client can miss one.
            self.broadcast(message, droppable=True, device=device)

    def device_message(self, device: Device) -> dict[str, Any]:
        session = device.session
        info = session.info
        return {
            "type": "device",
            "status": session.status.value,
            "error": session.last_error,
            "model": info.model,
            "firmware": info.firmware,
            "identity": info.identity,
            "model_tested": session.model_tested,
            # the preset file that stopped loading half-way (`import.undo`, `import.keep`)
            "interrupted_import": session.interrupted_import,
        }

    def devices_message(self) -> dict[str, Any]:
        """Every DSP at a glance (the device picker)."""
        entries = []
        for device in self.devices:
            session, state = device.session, device.store.state
            entries.append(
                {
                    "id": device.id,
                    "target": device.spec.target,
                    "demo": device.spec.demo,
                    "removable": device.removable,
                    "status": session.status.value,
                    "error": session.last_error,
                    "model": session.info.model,
                    "active_slot": state.active_slot,
                    "preset_name": state.preset_name,
                    "modified": state.modified,
                }
            )
        return {"type": "devices", "devices": entries}

    def _on_status(self, device: Device) -> None:
        self.broadcast(self.device_message(device), device=device)
        self.broadcast(self.devices_message())
        self.mute_all.on_status(device)
        self._tell_counters(device)  # the last ones before the DSP was lost

    def _on_profile(self, device: Device) -> None:
        """Another model was detected: its clients get the new channel counts and ranges."""
        profile = device.session.profile
        device.counters.resize(profile.input_count, profile.output_count)
        for client in list(self.clients):
            if client.device is device:
                self._send(client, self.hello_message(client))
        self._tell_counters(device)

    def clients_message(self) -> dict[str, Any]:
        names: dict[str, str] = {}
        read_only: dict[str, bool] = {}
        devices: dict[str, set[str]] = {}
        for cl in self.clients:
            names[cl.id] = cl.session.name
            read_only[cl.id] = cl.session.read_only
            open_devices = devices.setdefault(cl.id, set())
            if cl.device is not None:
                open_devices.add(cl.device.id)
        order = [device.id for device in self.devices]
        return {
            "type": "clients",
            "clients": [
                {
                    "id": cid,
                    "name": name,
                    "read_only": read_only[cid],
                    "devices": [d for d in order if d in devices[cid]],
                }
                for cid, name in sorted(names.items())
            ],
        }

    def settings_message(self, device: Device | None) -> dict[str, Any]:
        rate = self.config.meter_rate_hz if device is None else device.session.meter_rate_hz
        window = WINDOW_DEFAULT_S if device is None else device.counters.window_s
        return {"type": "settings", "meter_rate_hz": rate, "counters_window_s": window}

    def hello_message(self, client: Client) -> dict[str, Any]:
        device = client.device
        p = self.profile if device is None else device.session.profile
        return {
            "type": "hello",
            "client_id": client.id,
            "name": client.session.name,
            "device_id": None if device is None else device.id,
            "screen_locked": client.session.screen_locked,
            "read_only": client.session.read_only,
            # the view code, to hand to guests: for full sessions only
            "view_pin": None if client.session.read_only else self.config.view_pin,
            "server_version": __version__,
            # this socket's DSP is simulated (demo); unverified parameters are allowed on it
            "demo": device is not None and device.spec.demo,
            "experimental": self.config.experimental
            if device is None
            else self.config.allow_unverified(device.spec),
            "verified_kinds": sorted(HARDWARE_VERIFIED),
            "profile": {
                "input_count": p.input_count,
                "output_count": p.output_count,
                "preset_count": p.preset_count,
                "preset_memory": p.has_preset_memory,  # its stored presets can be backed up
                "peq_types": list(p.peq_types),
                "slopes": list(p.slopes),
                "ratios": list(c.COMPRESSOR_RATIOS),
                "freq_min_hz": p.freq_min_hz,
                "freq_max_hz": p.freq_max_hz,
                "freq_steps": p.freq_steps,
                "q_min": p.q_min,
                "q_max": p.q_max,
                "q_steps": p.q_steps,
                "delay_sample_rate_hz": p.delay_sample_rate_hz,
                "delay_max_ms": p.delay_max_ms,
                "meter_floor_db": p.meter_floor_db,
                "meter_clip_db": p.meter_clip_db,
            },
            "limits": LIMITS,
            "settings": self.settings_message(device),
        }

    # --- connection -------------------------------------------------------------------------------
    def _greet(self, client: Client) -> None:
        """Send the client its DSP, whole (or that it has none)."""
        self._send(client, self.hello_message(client))
        self._send(client, self.devices_message())
        device = client.device
        if device is None:
            return
        snap = device.store.snapshot()
        self._send(client, {"type": "snapshot", "rev": snap.rev, "state": snap.state})
        self._send(client, self.device_message(device))
        self._send(client, self.counters_message(device))

    def _move(self, source: Device | None, target: Device | None) -> None:
        """Give the clients of ``source`` another DSP, on the same socket."""
        moved = [client for client in self.clients if client.device is source]
        for client in moved:
            client.device = target
            self._greet(client)
        if moved:
            self.broadcast(self.clients_message())

    async def serve(
        self, websocket: WebSocket, session: ClientSession, device: Device | None = None
    ) -> None:
        device = device or self.devices.default
        client = Client(session, websocket, device)
        self.clients.add(client)
        client.sender = asyncio.create_task(self._sender(client))
        self._greet(client)
        self._send(client, self.mute_all.message())
        self.broadcast(self.clients_message())
        try:
            while True:
                try:
                    message = json.loads(await websocket.receive_text())
                except json.JSONDecodeError:
                    self._send(client, _result(None, "invalid", "message is not JSON"))
                    continue
                if not isinstance(message, dict):
                    self._send(client, _result(None, "invalid", "message must be an object"))
                    continue
                if self.auth.get(session.token) is None:  # logged out from another tab
                    await websocket.close(code=4401)
                    break
                if message.get("type") in BACKGROUND_TYPES:
                    # Do not wait for the DSP. The next values of a dragged control must reach
                    # the pipeline while this one is in flight, so that it coalesces them
                    # instead of replaying every step. Order is kept: up to the pipeline's
                    # queue, a write runs without yielding, and tasks start in creation order.
                    # A long sequence (an import, a recall on a slow link) can last longer than
                    # the client's silence limit (12 s): pings must still be answered meanwhile.
                    task = asyncio.create_task(self._dispatch(client, message))
                    client.writes.add(task)
                    task.add_done_callback(client.writes.discard)
                else:
                    await self._dispatch(client, message)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            self.clients.discard(client)
            if client.sender is not None:
                await cancel_and_wait(client.sender)
            self.broadcast(self.clients_message())

    async def _sender(self, client: Client) -> None:
        try:
            while True:
                message = await client.queue.get()
                await client.websocket.send_text(json.dumps(message))
        except asyncio.CancelledError:
            with contextlib.suppress(Exception):
                await client.websocket.close()
            raise
        except Exception:  # client went away
            with contextlib.suppress(Exception):
                await client.websocket.close()

    # --- requests ------------------------------------------------------------------------------
    async def _dispatch(self, client: Client, message: dict[str, Any]) -> None:
        kind = message.get("type")
        req = message.get("req")
        if kind == "ping":
            self._send(client, {"type": "pong", "req": req})
            return
        if client.session.screen_locked and kind not in SCREEN_LOCK_TYPES:
            self._send(client, _result(req, "screen_locked", "the screen is locked"))
            return
        if client.session.read_only and kind not in READ_ONLY_TYPES:
            self._send(client, _result(req, "read_only", "this access is read-only"))
            return
        try:
            extra = await self._handle(client, str(kind), message)
        except RequestError as exc:
            self._send(client, _result(req, exc.code, exc.message))
            return
        except ParamError as exc:
            self._send(client, _result(req, "invalid", str(exc)))
            return
        except PresetChangedError as exc:
            self._send(client, _result(req, "preset_changed", str(exc)))
            return
        except PresetBusyError as exc:
            self._send(client, _result(req, "presets_busy", str(exc)))
            return
        except PresetMemoryError as exc:
            self._send(client, _result(req, "preset_memory", str(exc)))
            return
        except RestoreInterruptedError as exc:
            result = _result(req, "restore_interrupted", str(exc))
            self._send(client, {**result, "slot": exc.slot})
            return
        except ImportInterruptedError as exc:
            self._send(client, _result(req, "import_interrupted", str(exc)))
            return
        except DeviceUnavailableError as exc:
            self._send(client, _result(req, "device_offline", str(exc)))
            return
        except PipelineClosedError as exc:
            self._send(client, _result(req, "device_offline", str(exc)))
            return
        except CommandTimeoutError as exc:
            self._send(client, _result(req, "device_timeout", str(exc)))
            return
        except Exception:
            # Always answer: the client would wait for nothing, then blame the network.
            log.exception("unexpected error while handling %r", kind)
            self._send(client, _result(req, "internal", "unexpected error: see the server's log"))
            return
        self._send(client, {**_result(req), **(extra or {})})

    def set_screen_lock(self, session: ClientSession, locked: bool) -> None:
        """Lock or unlock the screen of a browser session; all its tabs follow."""
        session.screen_locked = locked
        for client in [cl for cl in self.clients if cl.session is session]:
            self._send(client, {"type": "screen_lock", "locked": locked})

    async def _handle(
        self, client: Client, kind: str, message: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Handle a request; the fields returned are added to its (successful) result."""
        if kind not in DEVICE_TYPES:
            return await self._handle_server(client, kind, message)
        device = client.device
        if device is None:
            raise RequestError("no_device", "this server has no DSP yet: add one")
        session = device.session
        match kind:
            case "set":
                path, value = message.get("path"), message.get("value")
                if not isinstance(path, str):
                    raise RequestError("invalid", "path must be a string")
                write = session.resolve(path, value)
                if not write.hardware_verified and not self.config.allow_unverified(device.spec):
                    raise RequestError(
                        "experimental",
                        f"{write.kind} is not verified on a DSP 408 yet (use --experimental)",
                    )
                await session.write(path, value, client.id)
            case "preset.recall":
                await session.recall(_int(message, "slot"), client.id)
            case "preset.store":
                name = message.get("name")
                if not isinstance(name, str):
                    raise RequestError("invalid", "name must be a string")
                await session.store_preset(_int(message, "slot"), name, client.id)
            case "preset.import":
                data = _file(message.get("data"), PRESET_FILE_MAX_BYTES)
                slot = message.get("slot")
                if slot is not None:
                    slot = _int(message, "slot")
                name = message.get("name")
                if name is not None and not isinstance(name, str):
                    raise RequestError("invalid", "name must be a string")
                loaded = await session.import_preset(data, client.id, slot=slot, name=name)
                return {"name": loaded.name, "notes": list(loaded.notes)}
            case "changes":
                found = session.unsaved_changes()
                return {
                    "known": found is not None,
                    "changes": [c.as_dict() for c in found or []],
                }
            case "counters.reset":
                channels = message.get("channels")
                if channels is not None and not _strings(channels):
                    raise RequestError("invalid", "channels must be a list of channel paths")
                try:
                    device.counters.reset(channels, client.session.name)
                except ValueError as exc:
                    raise RequestError("invalid", str(exc)) from exc
                self._tell_counters(device)
            case "preset.export":
                exported = await session.export_preset(paced=client.session.read_only)
                return {
                    "filename": exported.filename,
                    "data": base64.b64encode(exported.data).decode("ascii"),
                    "notes": list(exported.notes),
                }
            case "presets.backup":
                self._require_verified("preset_backup", device)
                exported = await session.backup_presets(self._progress(client, message))
                return {
                    "filename": exported.filename,
                    "data": base64.b64encode(exported.data).decode("ascii"),
                    "notes": list(exported.notes),
                }
            case "presets.check":
                presets = session.check_backup(_file(message.get("data"), BACKUP_MAX_BYTES))
                return {
                    "presets": [{"slot": p.slot, "name": p.name, "error": p.error} for p in presets]
                }
            case "presets.restore":
                self._require_verified("preset_restore", device)
                data = _file(message.get("data"), BACKUP_MAX_BYTES)
                slots = message.get("slots")
                if not _ints(slots):
                    raise RequestError("invalid", "slots must be a list of integers")
                notes = await session.restore_presets(
                    data, slots, client.id, self._progress(client, message)
                )
                return {"notes": list(notes)}
            case "import.undo":
                return {"notes": list(await session.undo_import(client.id))}
            case "import.keep":
                session.keep_import()
            case "link.set":
                if not is_verified("link") and not self.config.allow_unverified(device.spec):
                    raise RequestError("experimental", "links are not verified on a DSP 408")
                side, groups = message.get("side"), message.get("groups")
                if not isinstance(side, str) or not _int_groups(groups):
                    raise RequestError("invalid", "side must be a string, groups lists of ints")
                await session.set_links(side, groups, client.id)
            case "settings.set":
                if "meter_rate_hz" not in message and "counters_window_s" not in message:
                    raise RequestError("invalid", "no setting given")
                # All checked before any is applied.
                rate = message.get("meter_rate_hz", session.meter_rate_hz)
                if isinstance(rate, bool) or not isinstance(rate, int | float):
                    raise RequestError("invalid", "meter_rate_hz must be a number")
                window = message.get("counters_window_s", device.counters.window_s)
                if isinstance(window, bool) or not isinstance(window, int):
                    raise RequestError("invalid", "counters_window_s must be an integer")
                session.meter_rate_hz = rate
                device.counters.window_s = window
                self.broadcast(self.settings_message(device), device=device)
                self._tell_counters(device)
            case "device.unlock":
                # Not a write to the DSP: any full session may give it its code.
                code = message.get("code")
                if not isinstance(code, str):
                    raise RequestError("invalid", "code must be a string")
                try:
                    accepted = await session.unlock(code)
                except ValueError as exc:
                    raise RequestError("invalid", str(exc)) from exc
                except NotLockedError as exc:
                    raise RequestError("not_locked", str(exc)) from exc
                if not accepted:
                    raise RequestError("wrong_code", "wrong DSP code")
                log.info("DSP %s unlocked with its code by %s", device.id, client.session.name)
            case "resync":
                await session.resync()
        return None

    def _require_verified(self, kind: str, device: Device) -> None:
        if not is_verified(kind) and not self.config.allow_unverified(device.spec):
            raise RequestError(
                "experimental", f"{kind} is not verified on a DSP 408 yet (use --experimental)"
            )

    def _progress(self, client: Client, message: dict[str, Any]) -> Callable[[int, int], None]:
        """Tell the client how far its long request is."""
        req = message.get("req")

        def send(done: int, total: int) -> None:
            self._send(client, {"type": "progress", "req": req, "done": done, "total": total})

        return send

    async def _handle_server(
        self, client: Client, kind: str, message: dict[str, Any]
    ) -> dict[str, Any] | None:
        """The requests about the server: they need no DSP."""
        match kind:
            case "mute_all":
                self.mute_all.trigger(client.id, client.session.name)
            case "mute_all.restore":
                await self.mute_all.restore(client.id, client.session.name)
            case "server.shutdown":
                await self.shutdown(client)
            case "screen.lock":
                self.set_screen_lock(client.session, True)
            case "screen.unlock":
                pin = message.get("pin")
                if not isinstance(pin, str):
                    raise RequestError("invalid", "pin must be a string")
                address = client.websocket.client.host if client.websocket.client else "unknown"
                try:
                    view_code = self.auth.check_pin(pin, address)
                except RateLimitedError as exc:
                    raise RequestError("rate_limited", str(exc)) from exc
                except LoginError as exc:
                    raise RequestError("wrong_code", "wrong code") from exc
                if view_code and not client.session.read_only:
                    # The view code must not hand a full session back to whoever holds it.
                    raise RequestError("wrong_code", "wrong code")
                self.set_screen_lock(client.session, False)
            case "device.add":
                return {"id": await self.add_device(client, message)}
            case "device.remove":
                await self.remove_device(client, message.get("id"))
            case _:
                raise RequestError("invalid", f"unknown message type {kind!r}")
        return None

    async def add_device(self, client: Client, message: dict[str, Any]) -> str:
        """Control one more DSP, until it is removed or the server stops; return its id."""
        address = message.get("address")
        if not isinstance(address, str):
            raise RequestError("invalid", "address must be a string")
        name, model, code = (message.get(key) for key in ("name", "model", "code"))
        if any(value is not None and not isinstance(value, str) for value in (name, model, code)):
            raise RequestError("invalid", "name, model and code must be strings")
        try:
            spec = parse_client_dsp(
                address, name=name, model=model or "auto", code=code,
                taken=[device.id for device in self.devices],
            )  # fmt: skip
            device = self.devices.add(spec)
        except NameTakenError as exc:
            raise RequestError("name_taken", str(exc)) from exc
        except DeviceExistsError as exc:
            raise RequestError("device_exists", str(exc)) from exc
        except ValueError as exc:
            raise RequestError("invalid", str(exc)) from exc
        self._watch(device)
        self._move(None, device)  # the first DSP: for every client, which had none
        log.info("DSP %s (%s) added by %s", device.id, spec.target, client.session.name)
        await device.start()
        self.broadcast(self.devices_message())
        return device.id

    async def remove_device(self, client: Client, device_id: object) -> None:
        """Disconnect from a DSP added by a client and forget it."""
        device = self.devices.get(device_id) if isinstance(device_id, str) else None
        if device is None:
            raise RequestError("invalid", "no such DSP")
        try:
            self.devices.discard(device)
        except ValueError as exc:
            raise RequestError("invalid", str(exc)) from exc
        self._unwatch(device)
        log.info("DSP %s removed by %s", device.id, client.session.name)
        await self.mute_all.forget(device)
        await device.stop()
        # After this request's result: its client may be on that DSP, and leaves it at once.
        task = asyncio.create_task(self._leave_device(device))
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    async def _leave_device(self, device: Device) -> None:
        """Tell every client that ``device`` is gone; close the sockets still on it, or keep them
        without a DSP when it was the last one."""
        if self.devices.default is None:
            self._move(device, None)
        self.broadcast(self.devices_message())
        await asyncio.sleep(REMOVED_FLUSH_S)
        for client in [cl for cl in self.clients if cl.device is device]:
            with contextlib.suppress(Exception):
                await client.websocket.close(code=REMOVED_CLOSE_CODE, reason="DSP removed")

    async def shutdown(self, client: Client) -> None:
        """Disconnect from the DSP cleanly, then stop the server (every client is told)."""
        if self.request_exit is None:
            raise RequestError("unsupported", "this server cannot be shut down from the app")
        log.warning("shutdown requested by %s", client.session.name)
        self.broadcast({"type": "shutdown", "by": client.session.name})
        # Closes the TCP connections: the DSPs are free for another client.
        await self.devices.stop()
        await asyncio.sleep(SHUTDOWN_FLUSH_S)
        self.request_exit()

    async def close_client_sessions(self, client_id: str) -> None:
        for client in [cl for cl in self.clients if cl.id == client_id]:
            with contextlib.suppress(Exception):
                await client.websocket.close(code=4401)


def _int(message: dict[str, Any], key: str) -> int:
    value = message.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise RequestError("invalid", f"{key} must be an integer")
    return value


def _file(data: object, max_bytes: int) -> bytes:
    """The bytes of a file sent in base64."""
    if not isinstance(data, str) or len(data) > max_bytes * 4 // 3 + 4:
        raise RequestError("invalid", f"data must be a file of {max_bytes} bytes at most in base64")
    try:
        return base64.b64decode(data, validate=True)
    except binascii.Error as exc:
        raise RequestError("invalid", "data is not valid base64") from exc


def _result(req: Any, error: str | None = None, message: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "result", "req": req, "ok": error is None}
    if error is not None:
        result["error"] = error
        result["message"] = message or error
    return result


def _ints(values: object) -> TypeGuard[list[int]]:
    return isinstance(values, list) and all(
        isinstance(i, int) and not isinstance(i, bool) for i in values
    )


def _strings(values: object) -> TypeGuard[list[str]]:
    return isinstance(values, list) and all(isinstance(value, str) for value in values)


def _int_groups(groups: object) -> TypeGuard[list[list[int]]]:
    return isinstance(groups, list) and all(_ints(group) for group in groups)
