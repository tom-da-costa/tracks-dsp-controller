import { describe, expect, it } from "vitest";
import { clipCount, formatDuration, formatTime, mergeCounters } from "./counters";
import type { ChannelCounters } from "./types";

function counters(over: Partial<ChannelCounters> = {}): ChannelCounters {
  return {
    since: 1000,
    by: null,
    peak_db: null,
    peak_at: null,
    clips: 0,
    clip_s: 0,
    clip_max_s: 0,
    clip_at: null,
    limit_s: null,
    limit_max_s: null,
    comp_s: null,
    comp_max_s: null,
    ...over,
  };
}

describe("counters", () => {
  it("shows a merged group as the highest of its members, with the matching times", () => {
    const a = counters({ since: 1500, by: "Bob", peak_db: 3, peak_at: 1600, clips: 2, clip_s: 1, clip_max_s: 0.8, clip_at: 1700 });
    const b = counters({ since: 1000, by: "Alice", peak_db: 9, peak_at: 1200, clips: 1, clip_s: 4, clip_max_s: 4, clip_at: 1300, limit_s: 5, limit_max_s: 3, comp_s: 0, comp_max_s: 0 });
    expect(mergeCounters([a, b])).toEqual({
      since: 1000,
      by: "Alice",
      peak_db: 9,
      peak_at: 1200,
      clips: 2,
      clip_s: 4,
      clip_max_s: 4,
      clip_at: 1700,
      limit_s: 5,
      limit_max_s: 3,
      comp_s: 0,
      comp_max_s: 0,
    });
    expect(a.clips).toBe(2); // left as it is
    expect(a.peak_db).toBe(3);
    expect(mergeCounters([])).toBeNull();
  });

  it("words durations", () => {
    const words = [0, 0.4, 9.94, 9.96, 59.4, 59.6, 185, 3599.6, 4320].map(formatDuration);
    expect(words.map((w) => w.replaceAll("\u00a0", " "))).toEqual([
      "0 s", "0.4 s", "9.9 s", "10 s", "59 s", "1 min 00 s", "3 min 05 s", "1 h 00 min", "1 h 12 min",
    ]);
  });

  it("keeps the clip count short", () => {
    expect([0, 1, 999, 1000].map(clipCount)).toEqual(["", "1", "999", "999+"]);
  });

  it("gives the date of a time that is not today's", () => {
    const at = new Date(2026, 10, 18, 21, 4).getTime() / 1000;
    expect(formatTime(at, "fr", new Date(2026, 10, 18, 23, 0))).toBe("21:04");
    expect(formatTime(at, "fr", new Date(2026, 10, 19, 1, 0))).toMatch(/18 nov.*21:04/);
  });
});
