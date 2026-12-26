import { beforeEach, describe, expect, it, vi } from "vitest";

const store = new Map<string, string>();
vi.stubGlobal("localStorage", {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => void store.set(k, v),
});

const { RoutingViewChoice } = await import("./routingview.svelte");

describe("routing view", () => {
  beforeEach(() => store.clear());

  it("shows the matrix and the cables by default", () => {
    const choice = new RoutingViewChoice();
    expect([choice.view, choice.grid, choice.cables]).toEqual(["both", true, true]);
  });

  it("shows one of them, and remembers it", () => {
    new RoutingViewChoice().set("grid");
    const grid = new RoutingViewChoice();
    expect([grid.grid, grid.cables]).toEqual([true, false]);
    grid.set("cables");
    const cables = new RoutingViewChoice();
    expect([cables.grid, cables.cables]).toEqual([false, true]);
  });

  it("ignores a choice it does not know: something always shows", () => {
    store.set("dsp408.routingView", "none");
    const choice = new RoutingViewChoice();
    choice.set("");
    expect(choice.view).toBe("both");
  });
});
