import { describe, expect, it } from "vitest";
import { deskLayout, deskPanes, paneOf, shownPane } from "./desk";

describe("channel page on a large screen", () => {
  it("scrolls where there is not enough room", () => {
    expect(deskLayout(360, 740)).toBeNull(); // phone
    expect(deskLayout(754, 1100)).toBeNull(); // 11-inch tablet, portrait
    expect(deskLayout(1600, 500)).toBeNull(); // wide but short window
  });

  it("shows one tab at a time on a tablet or a laptop, everything on a big screen", () => {
    expect(deskLayout(1100, 716)).toEqual({ all: false, side: false }); // 11-inch, landscape
    expect(deskLayout(1720, 951)).toEqual({ all: false, side: false }); // 1440 x 780 at 80 %
    expect(deskLayout(1920, 1100)).toEqual({ all: true, side: false });
    expect(deskLayout(2320, 1157)).toEqual({ all: true, side: true }); // 1920 x 945 at 80 %
  });

  it("has no tabs for an output on a big screen", () => {
    const big = { all: true, side: true };
    expect(deskPanes(true, big)).toEqual(["set"]);
    expect(deskPanes(false, big)).toEqual(["set", "geq"]); // the 31 bands take the whole width
  });

  it("keeps every setting reachable in every layout", () => {
    const blocks = { true: ["matrix", "filters", "eq", "delay", "comp", "limit"], false: ["filters", "eq", "geq", "gate", "delay"] } as const;
    for (const isOutput of [true, false]) {
      const panes = deskPanes(isOutput, { all: false, side: false });
      for (const block of blocks[`${isOutput}`]) expect(panes).toContain(paneOf(block));
      expect(panes).toContain("levels");
    }
    for (const block of ["gain", "mute", "phase"] as const) expect(paneOf(block)).toBeNull();
  });

  it("falls back to the first tab when the one picked does not exist here", () => {
    const panes = deskPanes(true, { all: false, side: false });
    expect(shownPane("dyn", panes)).toBe("dyn");
    expect(shownPane("geq", panes)).toBe("eq"); // from an input to an output
    expect(shownPane("dyn", deskPanes(true, { all: true, side: false }))).toBe("set");
  });
});
