import { describe, expect, it } from "vitest";
import {
  chainOut,
  chainPoint,
  compress,
  compressorCurve,
  type DynChain,
  dynBottom,
  dynZoom,
  gateCurve,
  ratioSlope,
  zoomPos,
} from "./dynamics";

const chain = (threshold_db: number | null, slope = 0, limit: number | null = null, knee_db = 0): DynChain => ({
  comp: threshold_db === null ? null : { threshold_db, knee_db, slope },
  limit,
});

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

  it("zooms in on what the compressor and the limiter do", () => {
    // Both flat: no empty half above them.
    expect(dynZoom(chain(-7.5, 0, -1.5))).toMatchObject({ bottom: -60, zoom: -20, right: 20, top: 5 });
    expect(dynZoom(chain(-13, 0.5, 5))).toMatchObject({ zoom: -30, right: 20, top: 10 });
    expect(dynZoom(chain(null, 0, 15))).toMatchObject({ zoom: 0, right: 30, top: 20 });
    expect(dynZoom(chain(-90))).toMatchObject({ bottom: -100, zoom: -100, right: 20, top: -40, lowX: 0, lowY: 0 });
    expect(dynZoom(chain(null))).toMatchObject({ zoom: -40, right: 20, top: 20 }); // both off
    for (let db = -90; db < 20; db += 0.5) {
      for (const c of [chain(db), chain(db, 0.5, null, 12), chain(null, 0, db)]) {
        const { zoom, right, top } = dynZoom(c);
        const knee = (c.comp?.knee_db ?? 0) / 2;
        expect(db - knee - zoom).toBeGreaterThanOrEqual(8); // the corner stays in view
        expect(right).toBeGreaterThan(db + knee);
        expect(top).toBeGreaterThan(chainOut(c, right));
      }
    }
  });

  it("keeps the unchanged part straight across the two scales", () => {
    for (const c of [chain(-7.5, 0, -1.5), chain(-55, 0.5), chain(null)]) {
      const scale = dynZoom(c);
      const { bottom, zoom, right, top, lowX, lowY } = scale;
      const at = (db: number) => [zoomPos(db, scale, right, lowX), zoomPos(db, scale, top, lowY)] as const;
      expect(at(bottom)).toEqual([0, 0]);
      expect(zoomPos(right, scale, right, lowX)).toBeCloseTo(1);
      expect(zoomPos(top, scale, top, lowY)).toBeCloseTo(1);
      const [[x1, y1], [x2, y2]] = [at((bottom + zoom) / 2), at(zoom + 8)];
      expect(y1 / x1).toBeCloseTo(y2 / x2);
    }
  });

  it("finds the input level from the output's", () => {
    const at = (c: DynChain, level: number) => chainPoint(c, level, 20);
    expect(at(chain(null), 12)).toEqual({ in: 12, out: 12 });
    expect(at(chain(-10, 0.25), -30)).toEqual({ in: -30, out: -30 });
    expect(at(chain(-10, 0.25), -5)).toEqual({ in: 10, out: -5 });
    for (const c of [chain(-10, 0.5, null, 12), chain(-10, 0.25, 0, 6), chain(0, 0, null, 12)]) {
      for (let db = -30; db < 5; db += 0.5) {
        const found = at(c, chainOut(c, db));
        const flat = c.comp?.slope === 0 ? c.comp.threshold_db : (c.limit ?? Infinity);
        if (chainOut(c, db) >= flat - 0.5) continue; // at the corner: next test
        expect(found.out).toBeCloseTo(chainOut(c, db), 5);
        expect(found.in).toBeCloseTo(db, 2);
      }
    }
  });

  it("stays at the corner where the curve is flat", () => {
    const corner = (c: DynChain, level: number) => chainPoint(c, level, 20).in;
    expect(corner(chain(-7.5, 0, -1.5), -7.5)).toBe(-7.5);
    expect(corner(chain(null, 0, 3), 3)).toBe(3);
    expect(corner(chain(-10, 0.5, 0), 0)).toBe(10); // limiter after the ratio
    expect(corner(chain(-10, 0.05), -10)).toBe(-10); // 1:20: hardly readable
    expect(corner(chain(0, 0, -5), -5)).toBe(-5); // limiter under the compressor
  });

  it("shows what the attack lets through above the curve", () => {
    const through = (level: number) => ({ in: level, out: level });
    expect(chainPoint(chain(-7.5, 0, -1.5), -3, 20)).toEqual(through(-3));
    expect(chainPoint(chain(-7.5, 0, -1.5), 0, 20)).toEqual(through(0)); // the limiter's attack too
    expect(chainPoint(chain(-10, 0.25), 0, 20)).toEqual(through(0)); // settled, it would take +30 dBu
    expect(dynZoom(chain(-7.5)).top).toBe(5); // room for it without a limiter
  });
});
