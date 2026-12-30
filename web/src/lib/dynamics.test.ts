import { describe, expect, it } from "vitest";
import { compress, compressorCurve, dynBottom, dynZoomBottom, gateCurve, ratioSlope } from "./dynamics";

describe("dynamics curves", () => {
  it("reads the DSP's ratio names", () => {
    expect(["1:1", "1:4", "1:20", "Limit", undefined].map(ratioSlope)).toEqual([1, 0.25, 0.05, 0, 1]);
  });

  it("hard knee: unchanged up to the threshold, then the ratio", () => {
    expect(compress(-20, -10, 0.25)).toBe(-20);
    expect(compress(-10, -10, 0.25)).toBe(-10);
    expect(compress(10, -10, 0.25)).toBe(-5);
    expect(compress(10, -10, 0)).toBe(-10);
  });

  it("soft knee: joins both lines and lowers the corner", () => {
    const at = (db: number) => compress(db, 0, 0, 12);
    expect(at(-6)).toBe(-6);
    expect(at(0)).toBeCloseTo(-1.5);
    expect(at(6)).toBe(0);
    expect(at(-6 + 1e-6)).toBeCloseTo(-6);
    expect(at(6 - 1e-6)).toBeCloseTo(0);
  });

  it("draws the corner, or a rounded knee, within the graph", () => {
    const comp = { threshold_db: 0, knee_db: 0 };
    expect(compressorCurve(comp, 0.5, -40, 30)).toEqual([
      [-40, -40],
      [0, 0],
      [30, 15],
    ]);
    const soft = compressorCurve({ ...comp, knee_db: 12 }, 0.5, -40, 30);
    expect(soft).toHaveLength(19);
    expect(soft.every(([, out], i) => i === 0 || out >= soft[i - 1]![1])).toBe(true);
    // Threshold outside of the graph: a straight line.
    expect(compressorCurve({ ...comp, threshold_db: 40 }, 0, -40, 30)).toHaveLength(2);
  });

  it("gate: nothing below the threshold, unchanged above", () => {
    expect(gateCurve(-50, -100, 30)).toEqual([
      [-100, -100],
      [-50, -100],
      [-50, -50],
      [30, 30],
    ]);
  });

  it("keeps low thresholds in view", () => {
    expect(dynBottom([0, 5])).toBe(-40);
    expect(dynBottom([-30])).toBe(-40);
    expect(dynBottom([0, -31])).toBe(-60);
    expect(dynBottom([-90])).toBe(-100);
  });

  it("zooms in from just under the first level changed", () => {
    expect(dynZoomBottom([0.5, 6.5])).toBe(-10);
    expect(dynZoomBottom([-12])).toBe(-20);
    expect(dynZoomBottom([-13, 5])).toBe(-30);
    expect(dynZoomBottom([-90])).toBe(-100);
    expect(dynZoomBottom([])).toBe(-40); // both off
    for (let db = -90; db <= 20; db += 0.5) {
      expect(db - dynZoomBottom([db])).toBeGreaterThanOrEqual(8); // the corner stays in view
    }
  });
});
