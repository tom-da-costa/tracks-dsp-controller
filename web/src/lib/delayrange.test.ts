import { describe, expect, it } from "vitest";
import { autoRange, delayRange, delayTicks, parseRange } from "./delayrange.svelte";

describe("delay range", () => {
  it("auto: the shortest range with room to increase the longest delay", () => {
    expect(autoRange([], 680)).toBe(2);
    expect(autoRange([0, 1.6], 680)).toBe(2);
    expect(autoRange([0, 1.7], 680)).toBe(5);
    expect(autoRange([450], 680)).toBe(680);
    expect(autoRange([680], 680)).toBe(680);
    expect(autoRange([3], 4)).toBe(4); // never beyond the DSP's maximum
  });

  it("a range picked is kept whatever the delays, up to the DSP's maximum", () => {
    delayRange.set(10);
    expect(delayRange.resolve([300], 680)).toBe(10);
    delayRange.set(200);
    expect(delayRange.resolve([0], 100)).toBe(100);
    delayRange.set("max");
    expect(delayRange.resolve([0], 680)).toBe(680);
    delayRange.set("auto");
    expect(delayRange.resolve([3], 680)).toBe(5);
  });

  it("reads saved choices, auto when unknown", () => {
    expect(["max", "50", "auto", "7", null].map(parseRange)).toEqual(["max", 50, "auto", "auto", "auto"]);
  });

  it("graduates every range with 6 marks at most", () => {
    expect(delayTicks(2)).toEqual([0, 0.5, 1, 1.5, 2]);
    expect(delayTicks(10)).toEqual([0, 2, 4, 6, 8, 10]);
    expect(delayTicks(680)).toEqual([0, 200, 400, 600]);
    for (const r of [2, 5, 10, 20, 50, 100, 200, 500, 680]) {
      expect(delayTicks(r).length).toBeGreaterThan(3);
      expect(delayTicks(r).length).toBeLessThanOrEqual(6);
    }
  });
});
