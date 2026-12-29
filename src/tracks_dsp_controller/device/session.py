"""Device session: owns the DSP connection, mirrors its state, polls meters, reconnects.

Lifecycle: ``connecting → initialising → online ↔ offline`` (docs/ARCHITECTURE.md §4), and
``locked`` while a DSP locked with a code waits for it. This is the only module that talks to the
transport.

With ``model="auto"`` the session reads the device's identity first and switches to the
protocol profile of the model it reports (DSP 408, 206 or 204); with a model key it refuses a
device that reports another model.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator, Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from typing import Any

from tracks_dsp_controller.aio import cancel_and_wait
from tracks_dsp_controller.device import backup, reader
from tracks_dsp_controller.device.pipeline import (
    CommandPipeline,
    CommandTimeoutError,
    PipelineClosedError,
)
from tracks_dsp_controller.device.transport import (
    DspConnection,
    TransportError,
    TransportTimeoutError,
    connection_for,
)
from tracks_dsp_controller.protocol import backup_file as bf
from tracks_dsp_controller.protocol import commands as cmd
from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol import preset_file as pf
from tracks_dsp_controller.protocol import responses as rsp
from tracks_dsp_controller.protocol.codecs import (
    PRESET_NAME_LENGTH,
    normalise_device_code,
    validate_name,
)
from tracks_dsp_controller.protocol.links import LinkError, link_requests, masks_for, normalise
from tracks_dsp_controller.protocol.meters import MeterError, MeterReading, decode_meters
from tracks_dsp_controller.protocol.preset_memory import FACTORY_NAME, PresetMemoryError
from tracks_dsp_controller.protocol.profile import (
    MODELS,
    TESTED_MODELS,
    ProtocolProfile,
    detect_model,
    load_profile,
)
from tracks_dsp_controller.state import changes as ch
from tracks_dsp_controller.state.convert import build_state
from tracks_dsp_controller.state.models import DeviceInfo, DeviceState
from tracks_dsp_controller.state.registry import ParamError, Write, resolve
from tracks_dsp_controller.state.store import StateStore

log = logging.getLogger(__name__)

METER_RATE_MIN_HZ = 1.0
METER_RATE_MAX_HZ = 10.0
RESYNC_DELAY_S = 0.5  # after a write left unanswered: let the link settle, then re-read
WRONG_CODE_DELAY_S = 2.0  # after a refused DSP code: slows down guessing
# A write is only sent if the DSP was seen on the preset shown less than this long ago (else it
# is asked first): a preset recalled on the front panel must not be overwritten with the old one.
SLOT_FRESH_S = 0.5
# On a slow link, that question would hold up every write: it is asked at most once every 10
# round trips, and at least every 5 s.
SLOT_FRESH_ROUND_TRIPS = 10
SLOT_FRESH_MAX_S = 5.0
# A recall takes about 3.2 s on a DSP 408: after one made on the front panel, the config is read
# at once, then again when it must be over.
RECALL_SETTLE_S = 4.0
# Exports asked by read-only sessions re-read the DSP at most this often: a config read keeps
# everything else waiting (writes, meters), and a guest must not hold the console.
PACED_READ_INTERVAL_S = 10.0
# A stored preset read while something was lost on the link, or stored meanwhile, is read again.
STORED_READ_ATTEMPTS = 4

# A multi-request sequence (recall, store, links, config read) can fail with these.
SEQUENCE_ERRORS = (
    TransportError,
    TransportTimeoutError,
    reader.UnexpectedResponseError,
    reader.DeviceLockedError,
    cm.ConfigError,
)
# Expected when connecting: anything else is a bug or an answer nobody foresaw, logged in full.
CONNECT_ERRORS = (
    TransportError,
    TransportTimeoutError,
    reader.UnexpectedResponseError,
    cm.ConfigError,
)


class DeviceStatus(StrEnum):
    STOPPED = "stopped"
    CONNECTING = "connecting"
    INITIALISING = "initialising"
    ONLINE = "online"
    OFFLINE = "offline"
    LOCKED = "locked"  # the DSP is locked with a code: waits for it (``unlock``)


class DeviceUnavailableError(RuntimeError):
    """The device is not online."""


class PresetChangedError(RuntimeError):
    """Another preset was recalled on the DSP itself: the request, made for the one shown until
    then, was not sent. The new one is being read."""


class ImportInterruptedError(DeviceUnavailableError):
    """A preset file stopped loading half-way (the outputs may be left muted)."""


class PresetBusyError(RuntimeError):
    """The stored presets are being backed up or restored."""


class RestoreInterruptedError(DeviceUnavailableError):
    """The restore of a backup stopped while ``slot`` was written: that preset may mix its old
    and new settings."""

    def __init__(self, slot: int, reason: BaseException) -> None:
        super().__init__(f"the restore stopped at {bf.slot_label(slot)}: {reason}")
        self.slot = slot


class NotLockedError(RuntimeError):
    """A code was given for a DSP that does not wait for one."""


class ModelError(RuntimeError):
    """The device is not a model this session can drive."""


@dataclass(frozen=True, slots=True)
class PresetImport:
    """Outcome of loading a preset file: its name (as the DSP can store it) and what did not
    load exactly (characters a channel name could not keep, fields that differ afterwards)."""

    name: str
    notes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class InterruptedImport:
    """A preset file whose loading stopped half-way: what is needed to undo it."""

    name: str  # the preset being loaded
    slot: int  # the active slot meanwhile
    before: cm.RawConfig  # the live setup before it
    expected: bytes  # the config it was to leave
    modified: bool | None  # whether the setup before it had unsaved changes


@dataclass(frozen=True, slots=True)
class PresetExport:
    filename: str
    data: bytes
    notes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BackupPreset:
    """One preset of a backup: what a restore would write, or why it would not."""

    slot: int
    name: str  # as the DSP can store it
    notes: tuple[str, ...] = ()
    config: cm.RawConfig | None = None  # None: refused, for the reason in ``error``
    error: str | None = None


def _error_text(exc: BaseException) -> str:
    """One line for the clients (a validation error, for example, has several)."""
    text = str(exc).strip()
    first = text.splitlines()[0] if text else type(exc).__name__
    return first if isinstance(exc, (*CONNECT_ERRORS, ModelError)) else f"unexpected error: {first}"


AUTO = "auto"

type StatusListener = Callable[[DeviceStatus, str | None], None]
type ProfileListener = Callable[[ProtocolProfile], None]
type ProfileFactory = Callable[[str], ProtocolProfile]
type MeterListener = Callable[[MeterReading | None], None]
type ConnectionFactory = Callable[[], DspConnection]
type ProgressListener = Callable[[int, int], None]  # presets done, presets in all


def clamp_meter_rate(hz: float) -> float:
    return max(METER_RATE_MIN_HZ, min(METER_RATE_MAX_HZ, float(hz)))


class DeviceSession:
    def __init__(
        self,
        host: str,
        port: int,
        profile: ProtocolProfile,
        store: StateStore,
        *,
        meter_rate_hz: float = 5.0,
        reconnect_min_s: float = 1.0,
        reconnect_max_s: float = 30.0,
        connection_factory: ConnectionFactory | None = None,
        model: str | None = None,
        profile_for: ProfileFactory | None = None,
        device_id: int | None = None,
        device_code: str | None = None,
    ) -> None:
        """``model``: None = use ``profile`` as is (no identity check), "auto" = detect the
        model, or a model key ("408", "206", "204") the device must report.
        ``device_id``: the ID number set on the DSP (its address); None = search for it.
        ``device_code``: the code of a DSP locked with one (else it waits in ``locked`` until
        ``unlock``). ``profile_for`` builds the profile of a model key (default: the built-in
        one)."""
        if model is not None and model != AUTO and model not in MODELS:
            raise ValueError(f"unknown model {model!r}; choose from auto, {', '.join(MODELS)}")
        self.host = host
        self.port = port
        if device_id is not None:
            profile = replace(profile, host_dst=device_id)
        self.device_id = device_id
        self.profile = profile
        self.model = model
        self._profile_for = profile_for or (lambda key: load_profile(model=key))
        self._profile_listeners: list[ProfileListener] = []
        self.store = store
        self._meter_rate_hz = clamp_meter_rate(meter_rate_hz)
        self.reconnect_min_s = reconnect_min_s
        self.reconnect_max_s = reconnect_max_s
        self._factory = connection_factory or self._default_connection
        self.status = DeviceStatus.STOPPED
        self.last_error: str | None = None
        self.info = DeviceInfo()
        self._raw: cm.RawConfig | None = None  # the last config read, as the DSP holds it
        self._status_listeners: list[StatusListener] = []
        self._meter_listeners: list[MeterListener] = []
        self._conn: DspConnection | None = None
        self._pipeline: CommandPipeline | None = None
        self._task: asyncio.Task[None] | None = None
        self._online = asyncio.Event()
        # Latest full value of each object parameter (PEQ band, filter, dynamics) written but
        # not acked yet: a partial write merges onto it rather than onto the acked state, so two
        # quick edits of different fields of one band both survive.
        self._inflight: dict[str, dict[str, Any]] = {}
        self._mutes = 0  # how many times every input was muted at once (mute_inputs)
        self._resync_task: asyncio.Task[None] | None = None
        # The DSP's code: given at start or accepted once; kept in memory only.
        self._device_code = None if device_code is None else normalise_device_code(device_code)
        self._code_entered = asyncio.Event()  # a code was entered while locked
        self._pending_code: str | None = None  # that code, tried at the next connection
        self._unlock_result: asyncio.Future[bool] | None = None
        # The stored preset of the active slot as the session last saw it (right after a recall
        # or a store), for the list of unsaved changes; None = not known (state/changes.py).
        self.reference: DeviceState | None = None
        # The DSP's front panel can recall a preset without telling anyone (``_watch_slot``).
        self._slot_seen_at = float("-inf")  # the DSP was on the store's active slot then
        self._settled_at: float | None = None  # when to read again after a front-panel recall
        self._write_order = asyncio.Lock()  # writes reach the queue in the order they came
        self._watch_task: asyncio.Task[None] | None = None
        # The config read shared by the exports of read-only sessions (``_paced_read``).
        self._raw_rev = 0  # ``store.rev`` once ``_raw`` was published: no change since if equal
        self._raw_at = float("-inf")
        self._paced_at = float("-inf")
        self._paced_task: asyncio.Task[None] | None = None
        self._interrupted: InterruptedImport | None = None
        # Backup and restore of the stored presets.
        self._presets_busy = False  # one at a time
        self._restoring: int | None = None  # the slot being written
        self._stores = 0  # how many presets were stored

    def _default_connection(self) -> DspConnection:
        # Built at each attempt, so host/port can change (embedded simulator, reconfiguration).
        return connection_for(self.host, self.port, self.profile)

    # --- listeners ------------------------------------------------------------------------------
    def on_status(self, listener: StatusListener) -> Callable[[], None]:
        self._status_listeners.append(listener)
        return lambda: self._status_listeners.remove(listener)

    def on_meters(self, listener: MeterListener) -> Callable[[], None]:
        self._meter_listeners.append(listener)
        return lambda: self._meter_listeners.remove(listener)

    def on_profile(self, listener: ProfileListener) -> Callable[[], None]:
        """Called when the session switches to another model's profile (before the snapshot)."""
        self._profile_listeners.append(listener)
        return lambda: self._profile_listeners.remove(listener)

    @property
    def model_key(self) -> str | None:
        """Model of the current profile ("408", "206", "204"), from its model name."""
        return detect_model(self.profile.model)

    @property
    def model_tested(self) -> bool:
        """Whether this project verified the current model on real hardware."""
        return self.model_key in TESTED_MODELS

    def _set_status(self, status: DeviceStatus, error: str | None = None) -> None:
        self.status = status
        self.last_error = error
        if status is DeviceStatus.ONLINE:
            self._online.set()
        else:
            self._online.clear()
        log.info("device %s%s", status.value, f": {error}" if error else "")
        self._tell_status()

    def _tell_status(self) -> None:
        for listener in list(self._status_listeners):
            try:
                listener(self.status, self.last_error)
            except Exception:
                log.exception("status listener failed")

    def _publish_meters(self, data: bytes | None) -> None:
        reading: MeterReading | None = None
        if data is not None:
            try:
                reading = decode_meters(data, self.profile)
            except MeterError as exc:
                log.debug("bad meter frame: %s", exc)
        for listener in list(self._meter_listeners):
            try:
                listener(reading)
            except Exception:
                log.exception("meter listener failed")

    # --- meter rate -----------------------------------------------------------------------------
    @property
    def meter_rate_hz(self) -> float:
        return self._meter_rate_hz

    @meter_rate_hz.setter
    def meter_rate_hz(self, hz: float) -> None:
        self._meter_rate_hz = clamp_meter_rate(hz)
        if self._pipeline is not None:
            self._pipeline.meter_interval = 1.0 / self._meter_rate_hz

    # --- lifecycle --------------------------------------------------------------------------------
    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="dsp-session")

    async def stop(self) -> None:
        for task in (self._resync_task, self._paced_task):
            if task is not None:
                with contextlib.suppress(Exception):  # it had failed: whoever waited was told
                    await cancel_and_wait(task)
        self._resync_task = self._paced_task = None
        if self._task is not None:
            await cancel_and_wait(self._task)
            self._task = None
        self._pending_code = None
        self._unlock_done(DeviceUnavailableError("the session stopped"))
        await self._teardown()
        self._set_status(DeviceStatus.STOPPED)

    async def wait_online(self, timeout: float | None = None) -> None:
        await asyncio.wait_for(self._online.wait(), timeout)

    async def _teardown(self) -> None:
        if self._watch_task is not None:
            await cancel_and_wait(self._watch_task)
            self._watch_task = None
        if self._pipeline is not None:
            await self._pipeline.stop()
            self._pipeline = None
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def _run(self) -> None:
        delay = self.reconnect_min_s
        while True:
            self._set_status(DeviceStatus.CONNECTING)
            try:
                pipeline = await self._bring_online()
            except reader.DeviceLockedError as exc:
                # The connection is closed meanwhile: the DSP stays free for its editor.
                await self._teardown()
                await self._wait_for_code(exc)
                delay = self.reconnect_min_s
                continue
            except Exception as exc:
                # Whatever went wrong, try again: this loop is the only way back online.
                if not isinstance(exc, (*CONNECT_ERRORS, ModelError)):
                    log.exception("unexpected error while connecting to the DSP")
                await self._teardown()
                self._unlock_done(exc)
                self._set_status(DeviceStatus.OFFLINE, _error_text(exc))
                await asyncio.sleep(delay)
                delay = min(delay * 2, self.reconnect_max_s)
                continue
            delay = self.reconnect_min_s
            reason = await pipeline.wait_closed()
            await self._teardown()
            self._set_status(DeviceStatus.OFFLINE, str(reason) or type(reason).__name__)
            await asyncio.sleep(delay)

    async def _bring_online(self) -> CommandPipeline:
        """Connect, read the whole DSP and start its command pipeline."""
        conn = self._factory()
        await conn.connect()
        self._conn = conn
        self._set_status(DeviceStatus.INITIALISING)
        await self._identify(conn)
        state = await self._read_state(conn, previous=None)
        self._unlock_done(True)
        self._review_interrupted(state)
        self._publish(self._after_reconnect(state))
        self._settled_at = None
        pipeline = CommandPipeline(
            conn,
            meter_interval=1.0 / self._meter_rate_hz,
            on_meters=self._publish_meters,
            # no frame at all for this long: the link is dead (4 s with the 0.5 s floor)
            dead_after_s=8 * self.profile.command_timeout_s,
        )
        self._pipeline = pipeline
        pipeline.start()
        self._set_status(DeviceStatus.ONLINE)
        if self.profile.active_slot_poll_s > 0:
            self._watch_task = asyncio.create_task(self._watch_slot(pipeline), name="dsp-watch")
        return pipeline

    # --- DSP code ---------------------------------------------------------------------------------
    def _code_to_try(self) -> str | None:
        return self._pending_code or self._device_code

    async def _wait_for_code(self, exc: reader.DeviceLockedError) -> None:
        """The DSP refused the code, or none is known: wait until one is entered (``unlock``),
        rather than trying the same code again and again."""
        if exc.wrong:
            if self._pending_code is not None:
                self._pending_code = None
                await asyncio.sleep(WRONG_CODE_DELAY_S)
                self._unlock_done(False)
            else:
                log.warning("the DSP refused its code (--dsp …#CODE): enter it in the app")
                self._device_code = None
        self._set_status(
            DeviceStatus.LOCKED, "wrong DSP code" if exc.wrong else "the DSP is locked with a code"
        )
        self._code_entered.clear()
        await self._code_entered.wait()

    def _unlock_done(self, outcome: bool | BaseException) -> None:
        """End a pending ``unlock``: accepted, refused, or failed (the DSP did not answer)."""
        if outcome is True and self._pending_code is not None:
            self._device_code, self._pending_code = self._pending_code, None
        waiter, self._unlock_result = self._unlock_result, None
        if waiter is None or waiter.done():
            return
        if isinstance(outcome, BaseException):
            waiter.set_exception(DeviceUnavailableError(f"the DSP did not answer: {outcome}"))
        else:
            waiter.set_result(outcome)

    async def unlock(self, code: str) -> bool:
        """Give a DSP waiting in ``locked`` its code. True once it is accepted (the session then
        reads the DSP), False when refused; ``ValueError`` for a malformed code,
        ``NotLockedError`` when the DSP does not wait for one."""
        code = normalise_device_code(code)
        if self.status is not DeviceStatus.LOCKED:
            raise NotLockedError(f"the DSP is not locked (it is {self.status.value})")
        if self._unlock_result is not None:
            raise NotLockedError("a code is being tried")
        self._pending_code = code
        self._unlock_result = asyncio.get_running_loop().create_future()
        waiter = self._unlock_result
        self._code_entered.set()
        return await waiter

    async def _identify(self, conn: reader.Requester) -> None:
        """Check the device's model and switch to its profile (``model`` "auto" or a key)."""
        if self.model is None:
            return
        identity = await reader.read_identity(conn, scan=self.device_id is None)
        address = conn.profile.host_dst  # remembered: tried first at the next connection
        detected = detect_model(identity)
        if self.model == AUTO:
            if detected is None:
                raise ModelError(
                    f"unknown device {identity!r}: only the DSP 408, 206 and 204 are supported"
                )
            key = detected
        else:
            if detected is not None and detected != self.model:
                raise ModelError(
                    f"the device is a DSP {detected} ({identity}), not a DSP {self.model}: "
                    "start with --model auto"
                )
            key = self.model
        if key != self.model_key:
            self.profile = replace(self._profile_for(key), host_dst=address)
            log.info("device %r: using the DSP %s profile", identity, key)
            if key not in TESTED_MODELS:
                log.warning(
                    "the DSP %s has not been tested by this project: its protocol was checked "
                    "against captures and other projects only",
                    key,
                )
            for listener in list(self._profile_listeners):
                try:
                    listener(self.profile)
                except Exception:
                    log.exception("profile listener failed")
        else:
            self.profile = replace(self.profile, host_dst=address)
        conn.profile = self.profile

    async def _read_state(
        self, conn: reader.Requester, previous: DeviceState | None
    ) -> DeviceState:
        summary = await reader.read_info(conn, self._code_to_try())
        raw = cm.decode_config(await reader.read_config_blob(conn), cm.layout_for(self.profile))
        await reader.activate(conn)
        self._raw = raw
        self._raw_at = time.monotonic()
        parts = summary.identity.split()
        self.info = DeviceInfo(
            identity=summary.identity,
            model=parts[0] if parts else "",
            firmware=parts[1] if len(parts) > 1 else "",
        )
        return build_state(
            raw,
            self.profile,
            info=self.info,
            preset_names=summary.preset_names,
            active_slot=summary.active_slot,
            previous=previous,
        )

    def _publish(self, state: DeviceState, *, preset_loaded: bool = False) -> None:
        """The state just read from the DSP, for every client."""
        self.store.replace(state, preset_loaded=preset_loaded)
        self._raw_rev = self.store.rev
        self._slot_seen_at = self._raw_at

    # --- a preset recalled on the DSP itself ---------------------------------------------------
    async def _watch_slot(self, pipeline: CommandPipeline) -> None:
        """Notice a preset recalled on the DSP's front panel, which tells nobody: ask for the
        active preset once in a while (``active_slot_poll_s``). A value changed on the panel is
        not seen this way: only a config read shows it (``--resync-interval``)."""
        while not pipeline.closed:
            await asyncio.sleep(max(self.profile.active_slot_poll_s, self._slot_fresh_s()))
            try:
                if self._settled_at is not None and time.monotonic() >= self._settled_at:
                    await self.resync()
                    self._settled_at = None
                else:
                    await self._check_slot(pipeline)
            except (CommandTimeoutError, PresetChangedError, DeviceUnavailableError):
                continue  # asked again next time, or being read
            except PipelineClosedError:
                return
            except Exception:
                log.exception("unexpected error while asking for the active preset")

    def _slot_fresh_s(self) -> float:
        round_trip = (self._conn.rtt.srtt if self._conn is not None else None) or 0.0
        return min(SLOT_FRESH_MAX_S, max(SLOT_FRESH_S, SLOT_FRESH_ROUND_TRIPS * round_trip))

    async def _check_slot(self, pipeline: CommandPipeline) -> None:
        """Ask the DSP for its active preset, unless it was just seen on the one shown."""
        if self.profile.active_slot_poll_s <= 0:
            return
        if time.monotonic() - self._slot_seen_at < self._slot_fresh_s():
            return
        reply = await pipeline.submit(cmd.GetActivePreset())
        self._expect_slot(reader.expect(reply, rsp.ActivePreset).slot)

    def _expect_slot(self, slot: int) -> None:
        """``slot`` is the DSP's active preset: read everything again if it is not the one the
        state is about, and refuse the request in progress (``PresetChangedError``)."""
        now = time.monotonic()
        if slot == self.store.state.active_slot:
            self._slot_seen_at = now
            return
        log.info("preset %d was recalled on the DSP itself: reading it", slot)
        self._settled_at = now + RECALL_SETTLE_S
        self._resync_soon(0.0)
        raise PresetChangedError(f"preset {slot} was recalled on the DSP itself: nothing was sent")

    # --- "modified" (unsaved changes) -------------------------------------------------------
    @staticmethod
    def _same_config(a: DeviceState, b: DeviceState) -> bool:
        return a.model_dump(exclude={"modified"}) == b.model_dump(exclude={"modified"})

    def _after_reconnect(self, state: DeviceState) -> DeviceState:
        """After a (re)connection: keep what we knew if the DSP is where we left it."""
        previous = self.store.state if self.store.rev else None
        if previous is None or previous.active_slot != state.active_slot:
            self.reference = None
            return state  # first connection, or another preset: unknown
        if (len(previous.inputs), len(previous.outputs)) != (len(state.inputs), len(state.outputs)):
            self.reference = None
            return state  # another model
        same = self._same_config(previous, state)
        return state.model_copy(update={"modified": previous.modified if same else True})

    def _with_modified(self, changes: tuple[tuple[str, Any], ...]) -> list[tuple[str, Any]]:
        """A write's changes, plus ``modified`` when it becomes true."""
        extra = [] if self.store.state.modified is True else [("modified", True)]
        return [*changes, *extra]

    def _apply_write(self, changes: tuple[tuple[str, Any], ...], origin: str) -> None:
        """A write's changes; back to the stored preset (every change undone), not modified."""
        self.store.apply(self._with_modified(changes), origin)
        reference = self.reference
        if reference is not None and ch.same_config(reference, self.store.state):
            self.store.apply([("modified", False)], origin)

    def unsaved_changes(self) -> list[ch.Change] | None:
        """What differs from the stored preset; None when the session does not know it."""
        reference, live = self.reference, self.store.state
        if reference is None or reference.active_slot != live.active_slot:
            return None
        try:
            return ch.changes(reference, live)
        except ValueError:  # another model since: unknown
            return None

    def _require_pipeline(self) -> CommandPipeline:
        if self.status is not DeviceStatus.ONLINE or self._pipeline is None:
            raise DeviceUnavailableError(f"device is {self.status.value}")
        return self._pipeline

    @contextlib.asynccontextmanager
    async def _sequence(self, what: str, *, abort: bool = True) -> AsyncIterator[reader.Requester]:
        """Run a multi-request sequence alone on the connection.

        If it fails half-way (no answer, a wrong answer), part of it may have reached the DSP and
        its state is unknown: with ``abort`` the connection is dropped, so the session reconnects
        and re-reads everything rather than showing a guess.
        """
        pipeline = self._require_pipeline()
        try:
            async with pipeline.exclusive() as conn:
                yield conn
        except (ParamError, PresetChangedError, PresetBusyError, PipelineClosedError):
            raise  # refused before anything was sent, or already closed
        except Exception as exc:
            if not isinstance(exc, SEQUENCE_ERRORS):
                log.exception("unexpected error during the %s", what)
            if abort:
                log.warning("%s failed (%s): reconnecting to re-read the DSP", what, exc)
                pipeline.abort(exc)
            raise DeviceUnavailableError(f"{what} failed: {exc}") from exc

    def _resync_soon(self, delay: float) -> None:
        """The state shown is in doubt: re-read everything in the background."""
        if self._resync_task is None or self._resync_task.done():
            self._resync_task = asyncio.create_task(self._resync_later(delay), name="dsp-resync")

    async def _resync_later(self, delay: float) -> None:
        await asyncio.sleep(delay)
        # Failing, it drops the connection: the reconnection re-reads everything.
        with contextlib.suppress(DeviceUnavailableError, PipelineClosedError):
            await self.resync(abort=True)

    # --- operations -------------------------------------------------------------------------------
    def resolve(self, path: str, value: Any) -> Write:
        """Validate a write without sending it (raises ``ParamError``)."""
        return resolve(path, value, self.store.state, self.profile)

    async def write(self, path: str, value: Any, origin: str) -> Write:
        """Send a parameter change; the store is updated after the device's ACK."""
        pipeline = self._require_pipeline()
        mutes = self._mutes
        # In turn: a write that finds the preset just checked must not overtake the ones that
        # wait for that check (without a check, this queues the write without yielding).
        async with self._write_order:
            await self._check_slot(pipeline)
            pending = self._inflight.get(path)
            if pending is not None and isinstance(value, dict):
                value = {**pending, **value}
            write = self.resolve(path, value)
            unmutes_input = path.startswith("inputs.") and write.kind == "mute" and value is False
            if unmutes_input and self._mutes != mutes:
                # It was waiting when every input was muted: it must not bring the sound back.
                raise ParamError("the inputs were all muted meanwhile")
            acked = pipeline.enqueue(
                write.request,
                on_ack=lambda: self._apply_write(write.changes, origin),
            )
            mine = {p: v for p, v in write.changes if isinstance(v, dict)}
            self._inflight.update(mine)
        try:
            await acked
        except CommandTimeoutError:
            log.info("a write was left unanswered: the DSP will be read again")
            self._resync_soon(RESYNC_DELAY_S)  # the DSP may or may not have applied it
            raise
        finally:
            for p, v in mine.items():
                if self._inflight.get(p) is v:
                    del self._inflight[p]
        return write

    async def mute_inputs(self, origin: str, on_muted: Callable[[int], object]) -> None:
        """Mute every input, ahead of the queued writes, whatever the preset is.

        ``on_muted`` gets each input that is on, even if the DSP's answer is then lost: it may
        have muted it. If some of the inputs are not muted (no answer, connection lost), raises
        like ``write``."""
        pipeline = self._require_pipeline()
        self._mutes += 1

        def turning_off(index: int) -> None:
            if not self.store.state.inputs[index].mute:
                on_muted(index)

        def acked(index: int) -> None:
            turning_off(index)  # again: a recall may have turned it on meanwhile
            self._apply_write(((f"inputs.{index}.mute", True),), origin)

        for i in range(len(self.store.state.inputs)):
            turning_off(i)

        # All of them, even those shown muted: a value changed on the front panel is not seen.
        # Linked inputs too: each one is then muted whatever the links are.
        results = await asyncio.gather(
            *(
                pipeline.enqueue(
                    cmd.SetMute(channel.index, True), on_ack=partial(acked, i), urgent=True
                )
                for i, channel in enumerate(self.store.state.inputs)
            ),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result

    async def recall(self, slot: int, origin: str) -> None:
        if not 0 <= slot <= self.profile.preset_count:
            raise ParamError(f"preset slot out of range: {slot}")
        async with self._sequence(f"recall of preset {slot}") as conn:
            self._check_not_restoring(slot)
            reader.expect(await conn.request(cmd.RecallPreset(slot)), rsp.Ack)
            state = await self._read_state(conn, previous=self.store.state)
        log.info("preset %d recalled by %s", slot, origin)
        self._publish(state.model_copy(update={"modified": False}), preset_loaded=True)
        self.reference = self.store.state.model_copy(deep=True)
        self._forget_interrupted()

    async def store_preset(self, slot: int, name: str, origin: str) -> None:
        if not 1 <= slot <= self.profile.preset_count:
            raise ParamError(f"user preset slot must be 1..{self.profile.preset_count}")
        try:
            validate_name(name, PRESET_NAME_LENGTH)
        except ValueError as exc:
            raise ParamError(str(exc)) from exc
        async with self._sequence(f"store to preset {slot}") as conn:
            self._check_not_restoring(slot)
            self._expect_slot(await reader.read_active_slot(conn))
            self._stores += 1
            reader.expect(await conn.request(cmd.SetPresetName(name)), rsp.Ack)
            reader.expect(await conn.request(cmd.StorePreset(slot)), rsp.Ack)
            await reader.activate(conn)
        log.info("preset %d stored as %r by %s", slot, name, origin)
        self.store.apply(
            [
                (f"presets.{slot - 1}.name", name),
                ("active_slot", slot),
                ("preset_name", name),
                ("modified", False),
            ],
            origin,
        )
        self.reference = self.store.state.model_copy(deep=True)

    async def set_links(self, side: str, groups: list[list[int]], origin: str) -> None:
        """Link channels of one side ("inputs" or "outputs") into ``groups`` of indices.

        Channels in no group are unlinked. A channel joining a group takes the settings of the
        group's first channel (the DSP copies them); the config is re-read afterwards.
        """
        if side not in ("inputs", "outputs"):
            raise ParamError(f"side must be inputs or outputs, not {side!r}")
        channels = self.store.state.inputs if side == "inputs" else self.store.state.outputs
        count = len(channels)
        first = 0 if side == "inputs" else self.profile.input_count
        now = sorted(
            {tuple(sorted([ch.index - first, *ch.linked])) for ch in channels if ch.linked}
        )
        try:
            requests = link_requests(masks_for(normalise(now, count), count), groups, first)
        except LinkError as exc:
            raise ParamError(str(exc)) from exc
        if not requests:
            return
        async with self._sequence(f"{side} link change") as conn:
            self._expect_slot(await reader.read_active_slot(conn))
            for request in requests:
                reader.expect(await conn.request(request), rsp.Ack)
            state = await self._read_state(conn, previous=self.store.state)
        log.info("%s links set to %s by %s", side, normalise(groups, count), origin)
        self._publish(state.model_copy(update={"modified": True}))

    async def import_preset(
        self, data: bytes, origin: str, *, slot: int | None = None, name: str | None = None
    ) -> PresetImport:
        """Load a preset file (.prs) into the live setup; with ``slot``, store it there too.

        Nothing is sent before the whole file is checked. The DSP's config is read first, the
        writes that differ are sent (``preset_file.plan_import``), then the config is read again
        and compared with the file. If the DSP is lost half-way, what the setup was before is
        kept: ``undo_import`` puts it back.
        """
        layout = cm.layout_for(self.profile)
        model = self.model_key or "408"
        try:
            blob = pf.decode_preset_file(data, model, layout)
        except pf.PresetFileError as exc:
            raise ParamError(str(exc)) from exc
        target = cm.decode_config(blob, layout)
        stored_name = pf.ascii_name(target.preset_name, PRESET_NAME_LENGTH) or "Imported"
        if slot is not None:
            # Checked before anything is sent, like the file.
            if not 1 <= slot <= self.profile.preset_count:
                raise ParamError(f"user preset slot must be 1..{self.profile.preset_count}")
            stored_name = stored_name if name is None else name
            try:
                validate_name(stored_name, PRESET_NAME_LENGTH)
            except ValueError as exc:
                raise ParamError(str(exc)) from exc
        started: InterruptedImport | None = None
        before = self.store.state
        try:
            async with self._sequence("preset import") as conn:
                self._expect_slot(await reader.read_active_slot(conn))
                current = cm.decode_config(await reader.read_config_blob(conn), layout)
                try:
                    plan = pf.plan_import(current, target, self.profile)
                except pf.PresetFileError as exc:
                    raise ParamError(str(exc)) from exc
                started = InterruptedImport(
                    stored_name, before.active_slot, current, plan.expected, before.modified
                )
                state, actual = await self._load(conn, plan)
        except DeviceUnavailableError as exc:
            if started is None:
                raise
            if self._interrupted is not None:
                # An import over a half-loaded one: the setup to go back to is the first one's.
                first = self._interrupted
                started = replace(started, before=first.before, modified=first.modified)
            self._interrupted = started
            raise ImportInterruptedError(str(exc)) from exc
        log.info("preset file %r loaded by %s (%d writes)", target.preset_name, origin,
                 len(plan.requests))  # fmt: skip
        self._publish(state.model_copy(update={"modified": True}), preset_loaded=True)
        self._forget_interrupted()
        notes = list(plan.notes)
        differing = pf.mismatches(plan.expected, actual, layout)
        if differing:
            log.warning("after loading the preset file, the DSP differs in %s", differing)
            notes.append("the DSP differs from the file in: " + ", ".join(differing))
        if slot is not None:
            await self.store_preset(slot, stored_name, origin)
        return PresetImport(stored_name, tuple(notes))

    async def _load(self, conn: reader.Requester, plan: pf.ImportPlan) -> tuple[DeviceState, bytes]:
        """Send an import's requests; return the state and the config read afterwards."""
        for request in plan.requests:
            reader.expect(await reader.ask(conn, request), rsp.Ack)
        state = await self._read_state(conn, previous=self.store.state)
        return state, self._raw.image if self._raw is not None else b""

    # --- an import that stopped half-way ---------------------------------------------------------
    @property
    def interrupted_import(self) -> str | None:
        """The preset that stopped loading half-way (the DSP may be left muted), if any."""
        return None if self._interrupted is None else self._interrupted.name

    def _review_interrupted(self, state: DeviceState) -> None:
        """Back online: forget the interrupted import if it left nothing to undo (nothing had
        reached the DSP, or everything had) or if the DSP is on another preset since."""
        left, raw = self._interrupted, self._raw
        if left is None or raw is None:
            return
        layout = cm.config_layout(raw)
        if (
            state.active_slot != left.slot
            or cm.config_layout(left.before) != layout
            or not pf.mismatches(left.before.image, raw.image, layout)
            or not pf.mismatches(left.expected, raw.image, layout)
        ):
            self._interrupted = None

    def _forget_interrupted(self) -> None:
        if self._interrupted is not None:
            self._interrupted = None
            self._tell_status()

    def keep_import(self) -> None:
        """Leave the DSP as an interrupted import left it, and stop offering to undo it."""
        self._forget_interrupted()

    async def undo_import(self, origin: str) -> tuple[str, ...]:
        """Put back the setup from before an interrupted import; return what could not be."""
        left = self._interrupted
        if left is None:
            raise ParamError("no interrupted import to undo")
        async with self._sequence("return to the setup from before the import") as conn:
            self._expect_slot(await reader.read_active_slot(conn))
            layout = cm.layout_for(self.profile)
            current = cm.decode_config(await reader.read_config_blob(conn), layout)
            try:
                plan = pf.plan_import(current, left.before, self.profile)
            except pf.PresetFileError as exc:
                raise ParamError(str(exc)) from exc
            state, actual = await self._load(conn, plan)
        log.info("setup from before the interrupted import put back by %s", origin)
        differing = pf.mismatches(left.before.image, actual, layout)
        self._publish(state.model_copy(update={"modified": True if differing else left.modified}))
        self._forget_interrupted()
        notes = list(plan.notes)
        if differing:
            notes.append("the DSP still differs in: " + ", ".join(differing))
        return tuple(notes)

    # --- export and config read ------------------------------------------------------------------
    async def _paced_read(self) -> None:
        """A recent config read, shared by everyone waiting for one, at most one every
        ``PACED_READ_INTERVAL_S``."""
        if self._paced_task is None or self._paced_task.done():
            age = time.monotonic() - self._raw_at
            if self._raw_rev == self.store.rev and age < PACED_READ_INTERVAL_S:
                self._require_pipeline()
                return
            self._paced_task = asyncio.create_task(self._read_in_turn(), name="dsp-paced-read")
        await asyncio.shield(self._paced_task)

    async def _read_in_turn(self) -> None:
        wait = self._paced_at + PACED_READ_INTERVAL_S - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            await self.resync()
        finally:
            self._paced_at = time.monotonic()

    async def export_preset(self, *, paced: bool = False) -> PresetExport:
        """The live setup as a preset file (.prs) for the official editor (re-read first).

        ``paced`` (read-only sessions): the read is shared and rate limited, so the answer can
        take up to ``PACED_READ_INTERVAL_S`` or miss a value changed on the front panel since."""
        if paced:
            await self._paced_read()
        else:
            await self.resync()
        raw = self._raw
        if raw is None:  # pragma: no cover - set by every config read
            raise DeviceUnavailableError("no configuration read yet")
        layout = cm.config_layout(raw)
        data = pf.encode_preset_file(raw.image, layout, self.info.identity or self.profile.model)
        channels: list[cm.RawInput | cm.RawOutput] = [*raw.inputs, *raw.outputs]
        notes = tuple(
            f"{ch.name or 'a channel'}: the PEQ bypass is not kept in a .prs file"
            for ch in channels
            if ch.peq_bypass
        )
        return PresetExport(pf.file_name(raw.preset_name), data, notes)

    # --- backup of the stored presets -------------------------------------------------------------
    # One request at a time through the pipeline, not in an ``exclusive`` sequence: it lasts from
    # seconds to minutes, and the meters, the writes and the Mute all must go on meanwhile.
    @contextlib.contextmanager
    def _stored_presets(self) -> Iterator[CommandPipeline]:
        pipeline = self._require_pipeline()
        if not self.profile.has_preset_memory:
            raise PresetMemoryError(f"not known on a {self.profile.model}")
        if self._presets_busy:
            raise PresetBusyError("a backup or a restore of the presets is in progress")
        self._presets_busy = True
        try:
            yield pipeline
        finally:
            self._presets_busy = False

    def _check_not_restoring(self, slot: int) -> None:
        """Neither recall nor store a preset that is half-written."""
        if slot == self._restoring:
            raise PresetBusyError(f"{bf.slot_label(slot)} is being restored")

    async def backup_presets(self, on_progress: ProgressListener | None = None) -> PresetExport:
        """Every user preset stored in the DSP, in one file (``backup_file``). Nothing is recalled:
        the sound does not change."""
        identity = self.info.identity or self.profile.model
        found: list[tuple[int, str, bytes]] = []
        notes: list[str] = []
        with self._stored_presets() as pipeline:
            count = self.profile.preset_count
            for slot in range(1, count + 1):
                name, blob = await self._read_stored(pipeline, slot)
                if on_progress is not None:
                    on_progress(slot, count)
                label = bf.slot_label(slot)
                if blob is None:
                    if name != FACTORY_NAME:
                        notes.append(f"{label} {name!r} holds the factory settings: left out")
                    continue
                layout = cm.layout_for(self.profile)
                try:
                    pf.check_config(cm.decode_config(blob, layout), self.profile)
                except pf.PresetFileError as exc:
                    notes.append(f"{label} {name!r} is saved, but could not be restored: {exc}")
                found.append((slot, name, pf.encode_preset_file(blob, layout, identity)))
        if not found:
            raise ParamError("no preset to back up: every slot holds the factory settings")
        now = time.localtime()
        log.info("%d stored presets backed up", len(found))
        return PresetExport(
            f"{self.profile.model} presets {time.strftime('%Y-%m-%d', now)}{bf.FILE_SUFFIX}",
            bf.encode_backup(found, now[:6]),
            tuple(notes),
        )

    async def _read_stored(self, pipeline: CommandPipeline, slot: int) -> tuple[str, bytes | None]:
        """Name and config blob of a stored preset (None: factory settings).

        The answers do not say what they hold: after a timeout, one could be taken for another's.
        Such a read counts only if the next one gives the same."""
        previous: tuple[str, bytes | None] | None = None
        error: Exception | None = None
        for _ in range(STORED_READ_ATTEMPTS):
            before = (self._stores, pipeline.stats.timeouts)
            try:
                read = await backup.read_preset(pipeline.submit, self.profile, slot)
            except (CommandTimeoutError, reader.UnexpectedResponseError, PresetMemoryError) as exc:
                error, previous = exc, None
                continue
            if before == (self._stores, pipeline.stats.timeouts) or read == previous:
                return read
            previous = read
        raise error or CommandTimeoutError(f"{bf.slot_label(slot)} could not be read reliably")

    def check_backup(self, data: bytes) -> list[BackupPreset]:
        """The presets of a backup file, checked for this DSP. Nothing is sent."""
        if not self.profile.has_preset_memory:
            raise PresetMemoryError(f"not known on a {self.profile.model}")
        try:
            files = bf.decode_backup(data, self.profile.preset_count)
        except pf.PresetFileError as exc:
            raise ParamError(str(exc)) from exc
        return [self._check_stored(slot, file) for slot, file in files.items()]

    def _check_stored(self, slot: int, file: bytes) -> BackupPreset:
        layout = cm.layout_for(self.profile)
        try:
            blob = pf.decode_preset_file(file, self.model_key or "408", layout)
        except pf.PresetFileError as exc:
            return BackupPreset(slot, "", error=str(exc))
        config = cm.decode_config(blob, layout)
        name = pf.ascii_name(config.preset_name, PRESET_NAME_LENGTH) or bf.slot_label(slot)
        try:
            pf.check_config(config, self.profile)
        except pf.PresetFileError as exc:
            return BackupPreset(slot, name, error=str(exc))
        plain, renamed = pf.with_ascii_names(config)
        if name != config.preset_name:
            renamed.insert(0, f"name {config.preset_name!r} written as {name!r}")
        notes = tuple(f"{bf.slot_label(slot)}: {note}" for note in renamed)
        return BackupPreset(slot, name, notes, replace(plain, preset_name=name))

    async def restore_presets(
        self,
        data: bytes,
        slots: Iterable[int],
        origin: str,
        on_progress: ProgressListener | None = None,
    ) -> tuple[str, ...]:
        """Write ``slots`` of a backup back to where they were; return what could not be exact.

        The whole file is checked before anything is sent. The live setup, the active preset and
        the other slots stay as they are."""
        presets = {preset.slot: preset for preset in self.check_backup(data)}
        wanted = sorted(set(slots))
        if not wanted:
            raise ParamError("no preset to restore")
        chosen: list[tuple[BackupPreset, cm.RawConfig]] = []
        for slot in wanted:
            preset = presets.get(slot)
            if preset is None:
                raise ParamError(f"{bf.slot_label(slot)} is not in this file")
            if preset.config is None:
                raise ParamError(f"{bf.slot_label(slot)}: {preset.error}")
            chosen.append((preset, preset.config))
        with self._stored_presets() as pipeline:
            for done, (preset, config) in enumerate(chosen, 1):
                await self._restore(pipeline, preset, config, origin)
                if on_progress is not None:
                    on_progress(done, len(chosen))
        log.info("presets %s restored by %s", ", ".join(map(bf.slot_label, wanted)), origin)
        return tuple(note for preset, _ in chosen for note in preset.notes)

    async def _restore(
        self, pipeline: CommandPipeline, preset: BackupPreset, config: cm.RawConfig, origin: str
    ) -> None:
        slot = preset.slot
        self._restoring = slot
        try:
            await backup.write_preset(pipeline.submit, self.profile, slot, cm.encode_config(config))
        except (
            PipelineClosedError,
            CommandTimeoutError,
            reader.UnexpectedResponseError,
            PresetMemoryError,
        ) as exc:
            log.warning("the restore of preset %d stopped: %s", slot, exc)
            if slot == self.store.state.active_slot:
                self.reference = None  # what the DSP holds there is not known any more
                self.store.apply([("modified", None)], origin)
            self._resync_soon(RESYNC_DELAY_S)  # its name may have changed
            raise RestoreInterruptedError(slot, exc) from exc
        finally:
            self._restoring = None
        changes: list[tuple[str, Any]] = [(f"presets.{slot - 1}.name", preset.name)]
        live = self.store.state
        if slot == live.active_slot:
            # The live setup did not change, but the preset it is compared with did.
            self.reference = build_state(
                config,
                self.profile,
                info=self.info,
                preset_names=[p.name for p in live.presets],
                active_slot=slot,
                previous=live,
            )
            changes.append(("modified", not ch.same_config(self.reference, live)))
        self.store.apply(changes, origin)

    async def resync(self, *, abort: bool = False) -> None:
        """Re-read the whole configuration (front-panel changes).

        ``abort``: the state is in doubt, so a failed re-read drops the connection (the
        reconnection re-reads everything); otherwise the known state simply stays."""
        async with self._sequence("configuration read", abort=abort) as conn:
            state = await self._read_state(conn, previous=self.store.state)
        previous = self.store.state
        recalled = previous.active_slot != state.active_slot
        if recalled:
            modified = None  # recalled from the front panel or another client
            self.reference = None
        elif self.reference is not None and ch.same_config(self.reference, state):
            modified = False  # back to the stored preset
        elif self._same_config(previous, state):
            modified = previous.modified
        elif self._settled_at is not None:
            modified = previous.modified  # a front-panel recall was not over at the last read
        else:
            modified = True  # changed from the front panel or another client
        self._publish(state.model_copy(update={"modified": modified}))
        if recalled:
            self._forget_interrupted()


__all__ = [
    "BackupPreset",
    "DeviceSession",
    "DeviceStatus",
    "DeviceUnavailableError",
    "ImportInterruptedError",
    "NotLockedError",
    "PipelineClosedError",
    "PresetBusyError",
    "PresetChangedError",
    "PresetMemoryError",
    "RestoreInterruptedError",
    "clamp_meter_rate",
]
