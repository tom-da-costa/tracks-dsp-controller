// The link to the server: heartbeat, dead-link detection, reconnection, no writes while down.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

class FakeSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  static all: FakeSocket[] = [];
  readyState = FakeSocket.CONNECTING;
  sent: { type: string; [key: string]: unknown }[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  constructor(public url: string) {
    FakeSocket.all.push(this);
  }
  send(data: string) {
    this.sent.push(JSON.parse(data));
  }
  close() {
    this.readyState = FakeSocket.CLOSED;
  }
  open() {
    this.readyState = FakeSocket.OPEN;
    this.onopen?.();
  }
  receive(message: object) {
    this.onmessage?.({ data: JSON.stringify(message) });
  }
  static last(): FakeSocket {
    return FakeSocket.all[FakeSocket.all.length - 1]!;
  }
}

const listeners = new Map<string, () => void>();
const fakeDocument = {
  hidden: false,
  title: "",
  addEventListener: (name: string, fn: () => void) => listeners.set(name, fn),
};

async function freshApp() {
  vi.resetModules();
  const { app } = await import("./app.svelte");
  app.view = "app";
  app.reconnectNow();
  return app;
}

beforeEach(() => {
  vi.useFakeTimers();
  FakeSocket.all = [];
  listeners.clear();
  fakeDocument.hidden = false;
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.stubGlobal("location", { protocol: "http:", host: "dsp.test" });
  vi.stubGlobal("document", fakeDocument);
  vi.stubGlobal("window", {
    addEventListener: (name: string, fn: () => void) => listeners.set(name, fn),
  });
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("link to the server", () => {
  it("is read-only and refuses requests while not connected", async () => {
    const app = await freshApp();
    expect(app.readOnly).toBe(true);
    const result = await app.request({ type: "set", path: "outputs.0.gain_db", value: 0 });
    expect(result).toMatchObject({ ok: false, error: "disconnected" });
    expect(FakeSocket.last().sent).toEqual([]);
  });

  it("sends a heartbeat while open", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    expect(app.connected).toBe(true);
    vi.advanceTimersByTime(4_000);
    ws.receive({ type: "pong", req: null });
    vi.advanceTimersByTime(4_000);
    expect(ws.sent.filter((m) => m.type === "ping").length).toBeGreaterThanOrEqual(2);
    expect(app.connected).toBe(true);
  });

  it("drops a silent (half-open) link and reconnects", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    vi.advanceTimersByTime(5_000);
    const pending = app.request({ type: "set", path: "outputs.0.gain_db", value: 0 });
    vi.advanceTimersByTime(8_000);
    expect(app.connected).toBe(false);
    expect(app.retries).toBe(1);
    expect(await pending).toMatchObject({ ok: false, error: "disconnected" });
    vi.advanceTimersByTime(1_000); // first retry after ~0.5 s (jittered)
    expect(FakeSocket.all.length).toBe(2);
    FakeSocket.last().open();
    expect(app.connected).toBe(true);
    expect(app.retries).toBe(0);
  });

  it("waits for a long request as long as it progresses", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    let result: unknown = null;
    void app.request({ type: "presets.backup" }).then((r) => (result = r));
    const { req } = ws.sent.at(-1)!;
    const wait = async (ms: number) => {
      for (let t = 0; t < ms; t += 4_000) {
        ws.receive({ type: "pong", req: null });
        await vi.advanceTimersByTimeAsync(4_000);
      }
    };
    await wait(40_000);
    app.progress = { what: "backup", done: 0, total: 20 };
    ws.receive({ type: "progress", req, done: 3, total: 20 });
    expect(app.progress).toEqual({ what: "backup", done: 3, total: 20 });
    await wait(40_000);
    expect(result).toBeNull();
    await wait(24_000); // 64 s without progress
    expect(result).toMatchObject({ ok: false, error: "timeout" });
    ws.receive({ type: "progress", req, done: 4, total: 20 }); // given up: ignored
    expect(app.progress.done).toBe(3);
  });

  it("gives up on a connection attempt that hangs", async () => {
    await freshApp();
    vi.advanceTimersByTime(9_000);
    expect(FakeSocket.all[0]!.readyState).toBe(FakeSocket.CLOSED);
    vi.advanceTimersByTime(1_000);
    expect(FakeSocket.all.length).toBe(2);
  });

  it("does not judge the silence of a hidden tab, checks it when shown again", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    fakeDocument.hidden = true;
    vi.advanceTimersByTime(60_000);
    expect(app.connected).toBe(true);
    fakeDocument.hidden = false;
    listeners.get("visibilitychange")?.();
    expect(ws.sent.at(-1)?.type).toBe("ping");
    vi.advanceTimersByTime(6_000); // no answer within ~5 s: dropped
    expect(app.connected).toBe(false);
  });

  it("reconnects at once when the network comes back", async () => {
    const app = await freshApp();
    FakeSocket.last().onclose?.({ code: 1006 });
    expect(app.connected).toBe(false);
    const before = FakeSocket.all.length;
    listeners.get("online")?.();
    expect(FakeSocket.all.length).toBe(before + 1);
  });

  it("clears the meters when the DSP goes offline", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    ws.receive({ type: "meters", seq: 1, levels: [-10] });
    expect(app.meters).not.toBeNull();
    ws.receive({ type: "device", status: "offline", error: "timed out", model: "DSP408" });
    expect(app.meters).toBeNull();
  });
});

describe("several DSPs on one server", () => {
  const devices = [
    { id: "main", status: "online", model: "DSP408" },
    { id: "delay", status: "online", model: "DSP206" },
  ];

  it("asks for the remembered DSP and follows the one the server gives", async () => {
    const store = new Map<string, string>([["dsp408.device", "gone"]]);
    const storage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => store.set(k, v),
    };
    vi.stubGlobal("localStorage", storage);
    vi.stubGlobal("sessionStorage", storage);
    const app = await freshApp();
    const ws = FakeSocket.last();
    expect(ws.url).toBe("ws://dsp.test/ws?device=gone");
    ws.open();
    ws.receive({ type: "hello", device_id: "main", settings: {}, screen_locked: false });
    expect(app.deviceId).toBe("main");
    expect(store.get("dsp408.device")).toBe("main");
  });

  it("switches to another DSP with a new connection and forgets the old state", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    expect(ws.url).toBe("ws://dsp.test/ws");
    ws.open();
    ws.receive({ type: "hello", device_id: "main", settings: {}, screen_locked: false });
    ws.receive({ type: "devices", devices });
    ws.receive({ type: "device", status: "online", model: "DSP408" });
    ws.receive({ type: "meters", seq: 1, levels: [-10] });
    expect(app.currentDevice?.model).toBe("DSP408");
    expect(fakeDocument.title).toBe("main · DSP 408");

    app.selectDevice("delay");
    expect(ws.readyState).toBe(FakeSocket.CLOSED);
    expect(app.status).toBeNull();
    expect(app.meters).toBeNull();
    expect(app.devices.length).toBe(2); // the overview stays while switching
    const next = FakeSocket.last();
    expect(next).not.toBe(ws);
    expect(next.url).toBe("ws://dsp.test/ws?device=delay");
    next.open();
    next.receive({ type: "hello", device_id: "delay", settings: {}, screen_locked: false });
    expect(app.deviceId).toBe("delay");
    app.selectDevice("delay"); // already there: nothing happens
    expect(FakeSocket.last()).toBe(next);
  });

  it("does not switch on a locked screen", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    ws.receive({ type: "hello", device_id: "main", settings: {}, screen_locked: true });
    app.selectDevice("delay");
    expect(FakeSocket.last()).toBe(ws);
    expect(app.deviceId).toBe("main");
  });

  it("adds a DSP and switches to it, or says why not", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    ws.receive({ type: "hello", device_id: "main", settings: {}, screen_locked: false });
    const dsp = { address: "10.0.0.2", name: "delay", model: "auto", code: "" };
    const refused = app.addDsp(dsp);
    ws.receive({ type: "result", req: ws.sent.at(-1)!.req, ok: false, error: "name_taken" });
    expect(await refused).toBe("Another DSP has this name");
    expect(app.deviceId).toBe("main");
    const added = app.addDsp(dsp);
    expect(ws.sent.at(-1)).toMatchObject({ type: "device.add", ...dsp });
    ws.receive({ type: "result", req: ws.sent.at(-1)!.req, ok: true, id: "delay" });
    expect(await added).toBeNull();
    expect(FakeSocket.last().url).toBe("ws://dsp.test/ws?device=delay");
  });

  it("moves to the first DSP when its own is removed, even on a locked screen", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    ws.receive({ type: "hello", device_id: "delay", settings: {}, screen_locked: true });
    ws.receive({ type: "devices", devices });
    expect(FakeSocket.last()).toBe(ws);
    ws.receive({ type: "devices", devices: devices.slice(0, 1) });
    expect(app.deviceId).toBe("main");
    expect(FakeSocket.last().url).toBe("ws://dsp.test/ws?device=main");
    expect(app.toasts.at(-1)?.text).toBe("delay was removed from the server");
  });

  it("has no DSP, gets the first one added, loses the last one, on the same connection", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    expect(app.noDsp).toBe(false); // not known yet
    const none = { type: "hello", device_id: null, settings: {}, screen_locked: false };
    ws.receive(none);
    ws.receive({ type: "devices", devices: [] });
    expect(app.noDsp).toBe(true);
    expect(app.readOnly).toBe(true);
    expect(app.canManageDsps).toBe(true);
    expect(fakeDocument.title).toBe("DSP");

    const added = app.addDsp({ address: "demo", name: "", model: "auto", code: "" });
    ws.receive({ ...none, device_id: "main" });
    ws.receive({ type: "devices", devices: devices.slice(0, 1) });
    ws.receive({ type: "snapshot", rev: 3, state: { outputs: [] } });
    ws.receive({ type: "device", status: "online", model: "DSP408" });
    ws.receive({ type: "result", req: ws.sent.at(-1)!.req, ok: true, id: "main" });
    expect(await added).toBeNull();
    expect(app.noDsp).toBe(false);
    expect(app.deviceId).toBe("main");
    expect(app.readOnly).toBe(false);
    expect(fakeDocument.title).toBe("main · DSP 408");
    expect(app.toasts).toEqual([]);

    ws.receive(none);
    ws.receive({ type: "devices", devices: [] });
    expect(app.noDsp).toBe(true);
    expect([app.deviceId, app.device, app.status, app.rev]).toEqual([null, null, null, 0]);
    expect(app.toasts.at(-1)?.text).toBe("main was removed from the server");
    expect(fakeDocument.title).toBe("DSP");
    expect(FakeSocket.last()).toBe(ws); // never reconnected
  });

  it("does not let a read-only access or a locked screen manage the DSPs", async () => {
    const app = await freshApp();
    const ws = FakeSocket.last();
    ws.open();
    ws.receive({ type: "hello", client_id: "me", device_id: "main", settings: {} });
    expect(app.canManageDsps).toBe(true);
    ws.receive({ type: "screen_lock", locked: true });
    expect(app.canManageDsps).toBe(false);
    ws.receive({ type: "screen_lock", locked: false });
    expect(app.canManageDsps).toBe(true);
    ws.receive({ type: "hello", device_id: "main", settings: {}, read_only: true });
    expect(app.canManageDsps).toBe(false);
  });
});
