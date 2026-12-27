import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

let store: Map<string, string>;
let states: object[];
const bridge = {
  appVersion: () => "1.2.3",
  saveFile: () => {},
  startServer: vi.fn(),
  serverState: () => JSON.stringify(states.length > 1 ? states.shift() : states[0]),
  stopServer: vi.fn(),
};

async function fresh() {
  vi.resetModules();
  return { direct: await import("./direct"), backend: await import("./backend") };
}

beforeEach(() => {
  store = new Map();
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => store.set(k, v),
    removeItem: (k: string) => store.delete(k),
  });
  vi.stubGlobal("TdspAndroid", bridge);
  vi.clearAllMocks();
});
afterEach(() => vi.unstubAllGlobals());

describe("direct mode", () => {
  it("does not exist in a browser", async () => {
    vi.stubGlobal("TdspAndroid", undefined);
    const { direct } = await fresh();
    store.set("dsp408.direct", "1");
    expect(direct.available()).toBe(false);
    expect(direct.wanted()).toBe(false);
  });

  it("waits for the server, uses it and forgets the tokens of the previous ones", async () => {
    store.set(
      "dsp408.tokens",
      JSON.stringify({ "http://127.0.0.1:1": "old", "http://192.168.1.20:8080": "kept" }),
    );
    states = [{ state: "starting" }, { state: "running", origin: "http://127.0.0.1:2", pin: "42" }];
    const { direct, backend } = await fresh();
    expect((await direct.start()).pin).toBe("42");
    expect(backend.backend()).toBe("http://127.0.0.1:2");
    expect(backend.recentBackends()).toEqual([]);
    expect(JSON.parse(store.get("dsp408.tokens")!)).toEqual({ "http://192.168.1.20:8080": "kept" });
    expect(direct.wanted()).toBe(true);
    expect([direct.restorePending(), direct.restorePending()]).toEqual([true, false]);
  });

  it("reports a server that did not start", async () => {
    states = [{ state: "failed", error: "no wheel" }];
    const { direct } = await fresh();
    await expect(direct.start()).rejects.toThrow("no wheel");
    expect(direct.wanted()).toBe(false);
  });

  it("remembers its DSPs, and only its own", async () => {
    states = [{ state: "running", origin: "http://127.0.0.1:2", pin: "42" }];
    const { direct } = await fresh();
    const dsp = { address: "192.168.1.50", name: "main", model: "auto" };
    direct.remember(dsp); // connected to a server: not ours to remember
    expect(direct.savedDsps()).toEqual([]);
    await direct.start();
    direct.remember(dsp);
    direct.remember({ ...dsp, address: "192.168.1.51" });
    expect(direct.savedDsps()).toEqual([{ ...dsp, address: "192.168.1.51" }]);
    direct.forget("main");
    expect(direct.savedDsps()).toEqual([]);
    direct.leave();
    expect(direct.wanted()).toBe(false);
    expect(bridge.stopServer).toHaveBeenCalled();
  });
});
