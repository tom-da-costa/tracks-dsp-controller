import { describe, expect, it } from "vitest";
import { autoRange, delayRange, delayRanges, delayTicks, nextRange, parseRange } from "./delayrange.svelte";

describe("delay range", () => {
  it("auto: the shortest range from 10 ms with room to increase the longest delay", () => {
    expect(autoRange([], 680)).toBe(10);
    expect(autoRange([0, 8], 680)).toBe(10);
    expect(autoRange([0, 8.1], 680)).toBe(20);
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
    expect(delayRange.resolve([3], 680)).toBe(10);
  });

  it("zooms one range at a time, up to the DSP's maximum", () => {
    expect(delayRanges(680)).toEqual([2, 5, 10, 20, 50, 100, 200, 500, 680]);
    expect(delayRanges(100)).toEqual([2, 5, 10, 20, 50, 100]);
    expect([-1, 0, 1].map((d) => nextRange(10, d as -1 | 0 | 1, 680))).toEqual([5, 10, 20]);
    expect(nextRange(2, -1, 680)).toBe(2);
    expect(nextRange(500, 1, 680)).toBe("max");
    expect(nextRange(680, 1, 680)).toBe("max");
    expect(nextRange(680, -1, 680)).toBe(500);
    expect(nextRange(50, 1, 100)).toBe("max");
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
