import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./app.svelte", () => ({ app: { screenLocked: false } }));

const replaced: string[] = [];
vi.stubGlobal("history", {
  state: null,
  replaceState: (_s: unknown, _t: string, url: string) => {
    replaced.push(url);
    location.hash = url;
  },
  pushState: (_s: unknown, _t: string, url: string) => (location.hash = url),
});
vi.stubGlobal("location", { hash: "" });

/** A fresh `nav`, as built when the page loads with `hash`. */
async function load(hash: string) {
  location.hash = hash;
  vi.resetModules();
  return (await import("./nav.svelte")).nav;
}

describe("navigation", () => {
  beforeEach(() => {
    replaced.length = 0;
  });

  it("every setting is a sub-tab of Params, Link and Routing included", async () => {
    const { PARAMS } = await import("./nav.svelte");
    for (const [key] of PARAMS) {
      const nav = await load(`#params/${key}`);
      expect([nav.tab, nav.param]).toEqual(["params", key]);
    }
    expect(PARAMS.map(([key]) => key)).toEqual(expect.arrayContaining(["link", "matrix"]));
    expect(replaced).toEqual([]);
  });

  it("sends the old Link and Matrix tabs to their sub-tabs", async () => {
    for (const key of ["link", "matrix"]) {
      const nav = await load(`#${key}`);
      expect([nav.tab, nav.param]).toEqual(["params", key]);
      expect(replaced.at(-1)).toBe(`#params/${key}`);
    }
  });

  it("DJ light, Peaks and Limiter calc are sub-tabs of …, their old addresses included", async () => {
    for (const key of ["loud", "peaks", "limiter"]) {
      const nav = await load(`#more/${key}`);
      expect([nav.tab, nav.tool]).toEqual(["more", key]);
      expect(replaced).toEqual([]);
    }
    for (const key of ["loud", "limiter"]) {
      const nav = await load(`#${key}`);
      expect([nav.tab, nav.tool]).toEqual(["more", key]);
      expect(replaced.at(-1)).toBe(`#more/${key}`);
    }
  });

  it("a menu folds and unfolds without changing the view", async () => {
    const nav = await load("#live");
    expect(nav.menu).toBe(null);
    nav.toggleMenu("params");
    expect([nav.menu, nav.tab, location.hash]).toEqual(["params", "live", "#live"]);
    nav.toggleMenu("more"); // one at a time
    expect([nav.menu, nav.tab]).toEqual(["more", "live"]);
    nav.toggleMenu("more");
    expect([nav.menu, nav.tab]).toEqual([null, "live"]);
  });

  it("shows a sub-tab once picked, and its menu can then be folded", async () => {
    const nav = await load("#live");
    nav.toggleMenu("params");
    nav.selectParam("delay");
    expect([nav.menu, nav.tab, location.hash]).toEqual(["params", "params", "#params/delay"]);
    nav.toggleMenu("params");
    expect([nav.menu, nav.tab, nav.param]).toEqual([null, "params", "delay"]);
  });

  it("opens a setting from a channel, and back returns to the channel", async () => {
    const nav = await load("#channels/outputs.2");
    nav.openParam("comp", "outputs.2");
    expect([nav.tab, nav.menu, nav.param, nav.reveal]).toEqual(["params", "params", "comp", "outputs.2"]);
    expect(location.hash).toBe("#params/comp");
    expect(replaced).toEqual([]); // an entry of its own in the history
    location.hash = "#channels/outputs.2"; // back
    nav.fromHash();
    expect([nav.tab, nav.channel]).toEqual(["channels", "outputs.2"]);
  });

  it("unfolds the menu of the view opened by its address, and folds it on another tab", async () => {
    const nav = await load("#more/limiter");
    expect(nav.menu).toBe("more");
    nav.select("presets");
    expect(nav.menu).toBe(null);
  });

  it("folds and unfolds a section from its starting state", async () => {
    const nav = await load("#channels/inputs.0");
    expect([nav.isOpen("peq"), nav.isOpen("geq", false)]).toEqual([true, false]);
    nav.toggle("peq");
    nav.toggle("geq", false);
    expect([nav.isOpen("peq"), nav.isOpen("geq", false)]).toEqual([false, true]);
  });
});
