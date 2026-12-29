import { describe, expect, it } from "vitest";
import {
  clipCount,
  formatDuration,
  formatTime,
  mergeCounters,
  windowLabel,
  WINDOWS_S,
} from "./counters";
import type { ChannelCounters } from "./types";

const activity = (count: number, total_s: number, longest_s: number) => ({ count, total_s, longest_s });
const NONE = activity(0, 0, 0);

function counters(over: Partial<ChannelCounters> = {}): ChannelCounters {
  return {
    since: 1000,
    by: null,
    peak_db: null,
    peak_at: null,
    clip: { ...NONE, last_at: null },
    limit: null,
    comp: null,
    recent: { clip: NONE, limit: null, comp: null },
    ...over,
  };
}

describe("counters", () => {
  it("shows a merged group as the highest of its members, with the matching times", () => {
    const a = counters({
      since: 1500,
      by: "Bob",
      peak_db: 3,
      peak_at: 1600,
      clip: { ...activity(2, 1, 0.8), last_at: 1700 },
      limit: { ...activity(1, 5, 5), last_at: 1650 },
      recent: { clip: activity(1, 0.2, 0.2), limit: activity(0, 0, 0), comp: null },
    });
    const b = counters({
      by: "Alice",
      peak_db: 9,
      peak_at: 1200,
      clip: { ...activity(1, 4, 4), last_at: 1300 },
      limit: { ...activity(3, 2, 1), last_at: null },
      recent: { clip: activity(0, 0, 0), limit: activity(3, 2, 1), comp: null },
    });
    const merged = {
      since: 1000,
      by: "Alice",
      peak_db: 9,
      peak_at: 1200,
      clip: { ...activity(2, 4, 4), last_at: 1700 },
      limit: { ...activity(3, 5, 5), last_at: 1650 },
      comp: null,
      recent: { clip: activity(1, 0.2, 0.2), limit: activity(3, 2, 1), comp: null },
    };
    expect(mergeCounters([a, b])).toEqual(merged);
    expect(mergeCounters([b, a])).toEqual(merged);
    expect(mergeCounters([a])).toEqual(a);
    expect(mergeCounters([])).toBeNull();
    const silent = mergeCounters([counters(), counters()]);
    expect([silent?.peak_db, silent?.clip.last_at]).toEqual([null, null]);
  });

  it("words the length of the sliding period", () => {
    const words = [...WINDOWS_S, 90].map((s) => windowLabel(s).replaceAll("\u00a0", " "));
    expect(words).toEqual([
      "1 min", "2 min", "5 min", "10 min", "15 min", "20 min", "30 min", "45 min", "1 h", "1 min 30 s",
    ]);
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
