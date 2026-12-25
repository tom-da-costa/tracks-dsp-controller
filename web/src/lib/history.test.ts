import { describe, expect, it } from "vitest";
import { LevelHistory } from "./history";
import type { Meters } from "./types";

const frame = (levels: (number | null)[], more: Partial<Meters> = {}): Meters => ({
  seq: 0,
  levels,
  ...more,
});
const first = { meters: [0], outputs: [] };

describe("level history", () => {
  it("keeps the last window only", () => {
    const h = new LevelHistory();
    for (let s = 0; s <= 20; s++) h.push(frame([-s]), s * 1000);
    const [points] = h.segments(first, 10_000, 1000);
    expect(points!.map((p) => p.at)).toEqual(Array.from({ length: 11 }, (_, i) => 10_000 + i * 1000));
  });

  it("draws the loudest sample and the most serious mark of a column", () => {
    const h = new LevelHistory();
    h.push(frame([0, -20], { comp: [true], limit: [false] }), 0);
    h.push(frame([0, -3], { comp: [true], limit: [true] }), 200);
    h.push(frame([0, -12], { comp: [true], limit: [false] }), 400);
    const segments = h.segments({ meters: [1], outputs: [0] }, 10_000, 10);
    expect(segments).toEqual([[{ at: 0, level: -3, mark: "limit" }]]);
  });

  it("merges the channels of a group", () => {
    const h = new LevelHistory();
    h.push(frame([-10, -5], { clip: [true, false] }), 0);
    expect(h.segments({ meters: [0, 1], outputs: [] }, 1000, 10)).toEqual([
      [{ at: 0, level: -5, mark: "clip" }],
    ]);
  });

  it("cuts the curve where the meters stopped", () => {
    const h = new LevelHistory();
    for (const at of [0, 1000, 8000, 9000]) h.push(frame([-10]), at);
    expect(h.segments(first, 10_000, 100).map((s) => s.length)).toEqual([2, 2]);
  });

  it("ignores frames without levels, and forgets everything on clear", () => {
    const h = new LevelHistory();
    h.push({ seq: 0, levels: null }, 0);
    expect(h.segments(first, 1000, 10)).toEqual([]);
    h.clear();
    expect(h.last).toBeNull();
  });

  it("does not grow without end", () => {
    const h = new LevelHistory();
    for (let s = 0; s < 2000; s++) h.push(frame([-10]), s * 1000);
    expect((h as unknown as { samples: unknown[] }).samples.length).toBeLessThan(340);
  });
});
