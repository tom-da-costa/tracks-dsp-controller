// Application state (Svelte 5 runes) and the WebSocket connection to the server.

import * as api from "./api";
import { isRemote, sameMinor, wsProtocols, wsUrl } from "./backend";
import { channelColor } from "./colors";
import * as direct from "./direct";
import { levelHistory } from "./history";
import { t } from "./i18n/index.svelte";
import { setPath } from "./paths";
import type {
  Change,
  ClientEntry,
  DeviceEntry,
  DeviceMessage,
  DeviceState,
  Hello,
  MasterMessage,
  LockMessage,
  Meters,
  ResultMessage,
  Settings,
} from "./types";

export interface Toast {
  id: number;
  text: string;
  kind: "error" | "info";
}

interface Pending {
  resolve: (result: ResultMessage) => void;
  timer: ReturnType<typeof setTimeout>;
}

const REQUEST_TIMEOUT_MS = 10_000;
// Preset recall (~3 s) and store (~7.5 s) on a DSP 408, plus re-reading the configuration
// (~50 requests: 23 s in all behind a link with 300 ms of latency, measured).
const SLOW_REQUEST_TIMEOUT_MS = 60_000;
// Unlocking a DSP (device.unlock): a new connection and the whole configuration read.
const SLOW_REQUESTS = new Set([
  "preset.recall",
  "preset.store",
  "preset.export",
  "resync",
  "link.set",
  "device.unlock",
]);
// Loading a preset file: up to a few hundred writes, then maybe a store (~7.5 s).
const IMPORT_TIMEOUT_MS = 180_000;
const ACTIVITY_INTERVAL_MS = 10_000;
// Link to the server: a ping every few seconds; with nothing received for a while (not even the
// pong), the link is presumed dead (half-open: Wi-Fi lost, phone asleep) and is dropped at once
// rather than waiting for the browser's own timeout, which can take minutes.
const PING_INTERVAL_MS = 4_000;
const SILENCE_TIMEOUT_MS = 12_000;
const CONNECT_TIMEOUT_MS = 8_000;
const RETRY_MIN_MS = 500;
const RETRY_MAX_MS = 5_000;
// The DSP picked in this tab (sessionStorage), and the default of new tabs (localStorage).
const DEVICE_KEY = "dsp408.device";
const DEFAULT_TITLE = "DSP"; // as in index.html

function savedDevice(): string | null {
  try {
    return sessionStorage.getItem(DEVICE_KEY) ?? localStorage.getItem(DEVICE_KEY);
  } catch {
    return null;
  }
}

function saveDevice(id: string): void {
  try {
    sessionStorage.setItem(DEVICE_KEY, id);
    localStorage.setItem(DEVICE_KEY, id);
  } catch {
    // not persisted: fine
  }
}

class App {
  view = $state<"loading" | "login" | "app" | "shutdown">("loading");
  /** Who shut the server down (the "shutdown" view). */
  shutdownBy = $state("");
  me = $state<api.Me | null>(null);
  hello = $state<Hello | null>(null);
  /** The DSP this tab controls (several DSPs on one server; the first one by default). */
  deviceId = $state<string | null>(savedDevice());
  /** Every DSP of the server at a glance. */
  devices = $state<DeviceEntry[]>([]);
  device = $state<DeviceState | null>(null);
  status = $state<DeviceMessage | null>(null);
  /** Control: the client that alone may write, if any (the `lock` messages). */
  lock = $state<LockMessage | null>(null);
  /** performance.now() deadline of the control's idle release (null when free). */
  lockDeadline = $state<number | null>(null);
  /** Master role (the `master` messages). */
  master = $state<MasterMessage | null>(null);
  /** Why the login screen is shown, e.g. "Disconnected by Alice" (cleared on login). */
  loginNotice = $state("");
  private versionChecked: string | null = null;
  /** Screen lock: this browser is read-only (the screen stays readable) until the access code
   * is typed (kept by the server on the session, so a reload stays locked). */
  screenLocked = $state(false);
  meters = $state.raw<Meters | null>(null);
  clients = $state<ClientEntry[]>([]);
  settings = $state<Settings | null>(null);
  connected = $state(false);
  /** Number of failed attempts since the link to the server was lost (0 while connected). */
  retries = $state(0);
  toasts = $state<Toast[]>([]);

  rev = $state(0); // of the device state: changes with every snapshot and patch
  private ws: WebSocket | null = null;
  private nextReq = 1;
  private pending = new Map<number, Pending>();
  private retryMs = RETRY_MIN_MS;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private watchdog: ReturnType<typeof setInterval> | null = null;
  private lastSeen = 0;
  private lastPing = 0;
  private toastId = 0;
  private lastActivity = 0;
  private stopped = false;
  private listening = false;

  // --- derived helpers ---------------------------------------------------------------------
  get lockedByOther(): boolean {
    return !!this.lock?.owner_id && this.lock.owner_id !== this.hello?.client_id;
  }

  get iAmMaster(): boolean {
    return !!this.master?.owner_id && this.master.owner_id === this.hello?.client_id;
  }

  get otherMaster(): boolean {
    return !!this.master?.owner_id && !this.iAmMaster;
  }

  /** Same rule as the server for adding and removing DSPs: refused to a read-only access, and
   * while another client has Control or is the master. */
  get canManageDsps(): boolean {
    return (
      this.connected &&
      !this.viewOnly &&
      !this.screenLocked &&
      !this.lockedByOther &&
      !this.otherMaster
    );
  }

  /** The current DSP's entry in the overview. */
  get currentDevice(): DeviceEntry | undefined {
    return this.devices.find((d) => d.id === this.deviceId);
  }

  /** The server has no DSP (started without one, or the last one was removed): this tab gets the
   * first one added, on the same connection. */
  get noDsp(): boolean {
    return this.hello?.device_id === null;
  }

  get iOwnLock(): boolean {
    return !!this.lock?.owner_id && this.lock.owner_id === this.hello?.client_id;
  }

  /** Colour of a channel ("inputs.0" / "outputs.3"); linked channels share their group's. */
  color(path: string): string {
    const [side, n] = path.split(".");
    const channels = side === "outputs" ? this.device?.outputs : this.device?.inputs;
    return channelColor(path, channels?.[Number(n)]?.linked);
  }

  /** Logged in with the view code (`--view-pin`): the server refuses every change. */
  get viewOnly(): boolean {
    return this.hello?.read_only ?? false;
  }

  /** True when this client cannot change anything: no server, no DSP, Control, screen lock or
   * a read-only access. */
  get readOnly(): boolean {
    return (
      !this.connected ||
      this.viewOnly ||
      this.lockedByOther ||
      this.screenLocked ||
      this.status?.status !== "online"
    );
  }

  /** True when the parameter kind has been verified on a real DSP 408. */
  verified(kind: string): boolean {
    return this.hello?.verified_kinds.includes(kind) ?? false;
  }

  /** True when this client may change parameters of this kind right now. */
  editable(kind: string): boolean {
    return !this.readOnly && (this.verified(kind) || !!this.hello?.experimental);
  }

  // --- lifecycle -------------------------------------------------------------------------------
  async start(): Promise<void> {
    if (direct.wanted()) {
      const error = await this.startDirect();
      if (error === null) return;
      this.loginNotice = error;
      this.view = "login";
      return;
    }
    const me = await api.currentSession().catch(() => null);
    if (me) {
      this.me = me;
      this.view = "app";
      this.connect();
    } else {
      this.view = "login";
    }
  }

  /** Control the DSP from this phone alone: start the app's own server and log in to it. The
   * DSPs added before are added again once connected (handle, "hello"). Returns the error. */
  async startDirect(): Promise<string | null> {
    try {
      const server = await direct.start();
      await this.login(server.pin, "");
      return null;
    } catch (exc) {
      direct.leave();
      return t("direct.failed", { error: exc instanceof Error ? exc.message : String(exc) });
    }
  }

  /** The app's own server forgets its DSPs when it stops: give them back. */
  private async restoreDsps(): Promise<void> {
    for (const dsp of direct.savedDsps()) {
      const error = await this.addDsp({ ...dsp, code: "" });
      if (error !== null) this.toast(error, "error");
    }
  }

  async login(pin: string, name: string, signal?: AbortSignal): Promise<void> {
    this.me = await api.login(pin, name, signal);
    this.loginNotice = "";
    this.view = "app";
    this.stopped = false;
    this.connect();
  }

  async logout(): Promise<void> {
    this.stopped = true;
    await api.logout();
    this.drop();
    this.reset();
    direct.leave();
    this.view = "login";
  }

  private reset(): void {
    this.resetDevice();
    this.devices = [];
    this.master = null;
    this.screenLocked = false;
    this.connected = false;
    this.retries = 0;
  }

  /** Forget what belongs to the DSP being left (another one is picked, or logout). */
  private resetDevice(): void {
    this.hello = null;
    this.lock = null;
    this.lockDeadline = null;
    this.clearDevice();
  }

  private clearDevice(): void {
    this.device = null;
    this.status = null;
    this.meters = null;
    levelHistory.clear();
    this.rev = 0;
  }

  /** Control another DSP of the server: a new connection, which gets its state. */
  selectDevice(id: string): void {
    if (this.screenLocked || id === this.deviceId) return;
    this.switchTo(id);
  }

  private switchTo(id: string): void {
    this.deviceId = id;
    saveDevice(id);
    this.drop();
    this.resetDevice();
    this.retryMs = RETRY_MIN_MS;
    if (!this.stopped && this.view === "app") this.connect();
  }

  private connect(): void {
    this.listen();
    if (this.retryTimer !== null) clearTimeout(this.retryTimer);
    this.retryTimer = null;
    const query = this.deviceId ? `?device=${encodeURIComponent(this.deviceId)}` : "";
    const ws = new WebSocket(wsUrl(`/ws${query}`), wsProtocols());
    this.ws = ws;
    this.lastSeen = Date.now();
    ws.onopen = () => {
      if (this.ws !== ws) return;
      this.connected = true;
      this.retries = 0;
      this.retryMs = RETRY_MIN_MS;
      this.lastSeen = Date.now();
    };
    ws.onmessage = (event) => {
      if (this.ws !== ws) return;
      this.lastSeen = Date.now();
      this.handle(JSON.parse(event.data as string));
    };
    ws.onclose = (event) => {
      if (this.ws !== ws) return;
      if (event.code === 4401) {
        this.loginNotice = event.reason;
        this.drop();
        this.reset();
        this.view = "login";
        return;
      }
      this.lost();
    };
    if (this.watchdog === null) this.watchdog = setInterval(() => this.check(), 1_000);
  }

  /** Forget the current socket (closing it if still open) and fail the pending requests. */
  private drop(): void {
    const ws = this.ws;
    this.ws = null;
    if (ws) {
      ws.onopen = ws.onmessage = ws.onclose = null;
      if (ws.readyState === WebSocket.CONNECTING || ws.readyState === WebSocket.OPEN) ws.close();
    }
    if (this.watchdog !== null) clearInterval(this.watchdog);
    this.watchdog = null;
    if (this.retryTimer !== null) clearTimeout(this.retryTimer);
    this.retryTimer = null;
    this.connected = false;
    this.meters = null; // stale levels must not stay on screen
    for (const [, p] of this.pending) {
      clearTimeout(p.timer);
      p.resolve({ type: "result", req: null, ok: false, error: "disconnected" });
    }
    this.pending.clear();
  }

  /** The link is gone: drop it and try again after a growing, jittered delay. */
  private lost(): void {
    this.drop();
    if (this.stopped) return;
    this.retries += 1;
    // A server restarted behind a proxy may refuse the socket without the 4401 code: ask once
    // in a while whether the session is still known, and show the login if not.
    if (this.retries % 3 === 0) void this.checkSession();
    // Jitter so that every client of a restarted server does not come back at the same instant.
    const delay = this.retryMs * (0.75 + Math.random() * 0.5);
    this.retryMs = Math.min(this.retryMs * 2, RETRY_MAX_MS);
    this.retryTimer = setTimeout(() => this.connect(), delay);
  }

  /** Another server than the page's may run another version: say so once per server version. */
  private async checkVersion(server: string | undefined): Promise<void> {
    if (!server || server === this.versionChecked) return;
    this.versionChecked = server;
    const mine = await api.frontendVersion();
    if (mine && !sameMinor(mine, server)) {
      this.toast(t("app.version_mismatch", { app: mine, server }), "error", 12000);
    }
  }

  private async checkSession(): Promise<void> {
    if ((await api.sessionState()) !== "expired" || this.connected || this.stopped) return;
    this.drop();
    this.reset();
    this.view = "login";
  }

  /** Reconnect now (the "Retry now" button, the page coming back, the network coming back). */
  reconnectNow(): void {
    if (this.stopped || this.view !== "app" || this.connected) return;
    this.drop();
    this.retryMs = RETRY_MIN_MS;
    this.connect();
  }

  /** Start over with a fresh snapshot (a missed update). */
  private reconnect(): void {
    this.drop();
    if (!this.stopped) this.connect();
  }

  /** Watchdog (every second): heartbeat while open, timeouts while connecting or silent. */
  private check(): void {
    const ws = this.ws;
    if (!ws) return;
    const now = Date.now();
    if (ws.readyState === WebSocket.CONNECTING) {
      if (now - this.lastSeen > CONNECT_TIMEOUT_MS) this.lost();
      return;
    }
    if (ws.readyState !== WebSocket.OPEN) return;
    // A hidden tab's timers are throttled (down to once a minute): do not judge the silence
    // there; the check resumes when the page is shown again (see listen()).
    if (document.hidden) return;
    if (now - this.lastSeen > SILENCE_TIMEOUT_MS) {
      this.lost();
      return;
    }
    if (now - this.lastPing >= PING_INTERVAL_MS) {
      this.lastPing = now;
      this.send({ type: "ping" });
    }
  }

  /** Page shown again or network back: reconnect at once, or check the link that looks open. */
  private listen(): void {
    if (this.listening || typeof window === "undefined") return;
    this.listening = true;
    const wake = () => {
      if (document.hidden) return;
      if (!this.connected) {
        this.reconnectNow();
      } else if (this.ws?.readyState === WebSocket.OPEN) {
        // It may be dead after a sleep: ping now and give the answer a few seconds.
        this.lastPing = Date.now();
        this.send({ type: "ping" });
        this.lastSeen = Math.max(this.lastSeen, Date.now() - SILENCE_TIMEOUT_MS + 5_000);
      }
    };
    document.addEventListener("visibilitychange", wake);
    window.addEventListener("online", wake);
    window.addEventListener("pageshow", wake);
  }

  // --- incoming --------------------------------------------------------------------------------
  private handle(msg: { type: string; [key: string]: unknown }): void {
    switch (msg.type) {
      case "hello":
        this.hello = msg as unknown as Hello;
        // The server falls back to its first DSP when the one asked for is unknown.
        if (this.hello.device_id === null) {
          if (this.device) this.toast(t("dsp.removed", { name: this.deviceId ?? "" }));
          this.deviceId = null;
          this.clearDevice();
          this.updateTitle();
          if (direct.restorePending()) void this.restoreDsps();
        } else if (this.hello.device_id && this.hello.device_id !== this.deviceId) {
          this.deviceId = this.hello.device_id;
          saveDevice(this.deviceId);
        }
        this.settings = this.hello.settings;
        this.screenLocked = this.hello.screen_locked;
        if (isRemote()) void this.checkVersion(this.hello.server_version);
        break;
      case "snapshot":
        this.device = msg.state as DeviceState;
        this.rev = msg.rev as number;
        break;
      case "patch": {
        const rev = msg.rev as number;
        if (!this.device || rev !== this.rev + 1) {
          this.reconnect(); // missed an update: start over with a fresh snapshot
          return;
        }
        for (const change of msg.changes as Change[]) setPath(this.device, change.path, change.value);
        this.rev = rev;
        break;
      }
      case "meters":
        this.meters = msg as unknown as Meters;
        levelHistory.push(this.meters, performance.now());
        break;
      case "device":
        this.status = msg as unknown as DeviceMessage;
        if (this.status.status !== "online") this.meters = null; // no stale levels
        this.updateTitle();
        break;
      case "lock":
        this.lock = msg as unknown as LockMessage;
        this.lockDeadline =
          this.lock.idle_remaining_s === null
            ? null
            : performance.now() + this.lock.idle_remaining_s * 1000;
        break;
      case "shutdown":
        // The server is going away for good: stop reconnecting.
        this.shutdownBy = String(msg.by ?? "");
        this.stopped = true;
        this.drop();
        this.view = "shutdown";
        break;
      case "master":
        this.master = msg as unknown as MasterMessage;
        break;
      case "screen_lock":
        this.screenLocked = msg.locked as boolean;
        break;
      case "clients":
        this.clients = msg.clients as ClientEntry[];
        break;
      case "devices":
        this.devices = msg.devices as DeviceEntry[];
        // This tab's DSP was removed: on to the first one, even behind a locked screen.
        if (this.hello?.device_id && this.devices[0] && !this.currentDevice) {
          this.toast(t("dsp.removed", { name: this.deviceId ?? "" }));
          this.switchTo(this.devices[0].id);
          return;
        }
        this.updateTitle();
        break;
      case "pong":
        break; // only proves the link is alive (lastSeen)
      case "settings":
        this.settings = msg as unknown as Settings;
        break;
      case "result": {
        const result = msg as unknown as ResultMessage;
        const pending = result.req === null ? undefined : this.pending.get(result.req);
        if (pending) {
          clearTimeout(pending.timer);
          this.pending.delete(result.req as number);
          pending.resolve(result);
        }
        break;
      }
    }
  }

  /** The tab / home-screen title: the DSP's name and its detected model ("DSP206" -> "DSP 206"). */
  private updateTitle(): void {
    const model = this.status?.model ? this.status.model.replace(/^DSP\s*/, "DSP ") : "";
    const title = [this.deviceId ?? "", model].filter(Boolean).join(" · ");
    document.title = title || DEFAULT_TITLE;
  }

  // --- outgoing --------------------------------------------------------------------------------
  private send(message: object): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(message));
  }

  request(message: { type: string; [key: string]: unknown }): Promise<ResultMessage> {
    const req = this.nextReq++;
    if (this.ws?.readyState !== WebSocket.OPEN) {
      return Promise.resolve({
        type: "result",
        req,
        ok: false,
        error: "disconnected",
        message: "not connected to the server",
      });
    }
    return new Promise((resolve) => {
      const timeout =
        message.type === "preset.import"
          ? IMPORT_TIMEOUT_MS
          : SLOW_REQUESTS.has(message.type)
            ? SLOW_REQUEST_TIMEOUT_MS
            : REQUEST_TIMEOUT_MS;
      const timer = setTimeout(() => {
        this.pending.delete(req);
        resolve({ type: "result", req, ok: false, error: "timeout", message: "no answer" });
      }, timeout);
      this.pending.set(req, { resolve, timer });
      this.send({ ...message, req });
    });
  }

  /** Send a request; show a toast if it fails. Returns true on success. */
  async run(message: { type: string; [key: string]: unknown }): Promise<boolean> {
    return (await this.call(message)).ok;
  }

  /** Like ``run``, but returns the whole result. */
  async call(message: { type: string; [key: string]: unknown }): Promise<ResultMessage> {
    this.activity(true);
    const result = await this.request(message);
    if (!result.ok) {
      this.toast(
        result.error === "disconnected" ? t("error.change_lost") : this.errorText(result),
        "error",
      );
    }
    return result;
  }

  set(path: string, value: unknown): Promise<boolean> {
    return this.run({ type: "set", path, value });
  }

  lockScreen(): Promise<boolean> {
    return this.run({ type: "screen.lock" });
  }

  /** Unlock the screen with the access code; returns the error message, or null on success. */
  async unlockScreen(pin: string): Promise<string | null> {
    const result = await this.request({ type: "screen.unlock", pin });
    return result.ok ? null : this.errorText(result);
  }

  /** Give a DSP locked with a code its code; returns the error message, or null once the DSP
   * accepted it (the server then reads it: the status goes back to online). */
  async unlockDsp(code: string): Promise<string | null> {
    const result = await this.request({ type: "device.unlock", code });
    if (result.ok) return null;
    return result.error === "wrong_code" ? t("banner.dsp_code_wrong") : this.errorText(result);
  }

  /** Have the server control one more DSP, and show it in this tab; returns the error message,
   * or null on success. */
  async addDsp(dsp: {
    address: string;
    name: string;
    model: string;
    code: string;
  }): Promise<string | null> {
    const result = await this.request({ type: "device.add", ...dsp });
    if (!result.ok) return this.errorText(result);
    if (result.id) {
      direct.remember({ address: dsp.address, name: result.id, model: dsp.model });
      this.selectDevice(result.id);
    }
    return null;
  }

  async removeDsp(id: string): Promise<boolean> {
    const removed = await this.run({ type: "device.remove", id });
    if (removed) direct.forget(id);
    return removed;
  }

  /** A refused request in words: the server's error code in the UI's language (its English
   * message only for the details of `invalid` and of unknown codes). */
  errorText(result: { error?: string; message?: string; owner?: string | null }): string {
    const message = result.message ?? result.error ?? "?";
    switch (result.error) {
      case "disconnected":
        return t("error.disconnected");
      case "timeout":
        return t("error.timeout");
      case "locked": {
        const name = this.lockedByOther ? this.lock?.owner_name : null;
        return name ? t("error.locked", { name }) : t("error.locked_other");
      }
      case "screen_locked":
        return t("error.screen_locked");
      case "read_only":
        return t("error.read_only");
      case "master_taken":
      case "not_master": {
        const name = this.iAmMaster ? null : this.master?.owner_name;
        return name ? t("error.master_taken", { name }) : t("error.not_master");
      }
      case "wrong_code":
        return t("error.wrong_code");
      case "rate_limited":
        return t("error.rate_limited");
      case "logins_blocked":
        return t("error.logins_blocked", { name: result.owner ?? "?" });
      case "device_offline":
        return t("error.device_offline");
      case "name_taken":
        return t("error.name_taken");
      case "device_exists":
        return t("error.device_exists");
      case "no_device":
        return t("dsp.none");
      case "not_locked":
        return t("error.not_locked");
      case "device_timeout":
        return t("error.device_timeout");
      case "experimental":
        return t("error.experimental");
      case "unsupported":
        return t("error.unsupported");
      case "invalid":
        return t("error.invalid", { message });
      default:
        return t("error.other", { message });
    }
  }

  /** Report a user interaction (throttled). Resets the local lock countdown when we own it. */
  activity(force = false): void {
    if (this.screenLocked) return; // taps on a locked screen are not activity
    const now = Date.now();
    if (this.iOwnLock && this.lock) {
      this.lockDeadline = performance.now() + this.lock.idle_timeout_s * 1000;
    }
    if (!force && now - this.lastActivity < ACTIVITY_INTERVAL_MS) return;
    this.lastActivity = now;
    if (!force) this.send({ type: "activity" });
  }

  toast(text: string, kind: Toast["kind"] = "info", durationMs = 4000): void {
    const id = ++this.toastId;
    this.toasts.push({ id, text, kind });
    setTimeout(() => {
      this.toasts = this.toasts.filter((t) => t.id !== id);
    }, durationMs);
  }
}

export const app = new App();
