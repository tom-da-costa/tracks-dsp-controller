import { describe, expect, it } from "vitest";
import {
  clipCount,
  formatDuration,
  formatHeld,
  formatPercent,
  formatTime,
  mergeCounters,
  percentNumber,
  shortDuration,
  stayedOn,
  windowLabel,
  WINDOWS_S,
} from "./counters";
import type { ChannelCounters } from "./types";

const activity = (count: number, total_s: number, longest_s: number) => ({
  count,
  percent: total_s, // of 100 s with sound
  held_percent: 0,
  total_s,
  longest_s,
});
const NONE = activity(0, 0, 0);

function counters(over: Partial<ChannelCounters> = {}): ChannelCounters {
  return {
    since: 1000,
    by: null,
    peak_db: null,
    peak_at: null,
    sound_s: 0,
    clip: { ...NONE, last_at: null },
    limit: null,
    comp: null,
    recent: { peak_db: null, peak_at: null, sound_s: 0, clip: NONE, limit: null, comp: null },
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
      sound_s: 100,
      clip: { ...activity(2, 1, 0.8), last_at: 1700 },
      limit: { ...activity(1, 5, 5), last_at: 1650 },
      recent: { peak_db: 2, peak_at: 1650, sound_s: 0, clip: activity(1, 0.2, 0.2), limit: activity(0, 0, 0), comp: null },
    });
    const b = counters({
      by: "Alice",
      peak_db: 9,
      peak_at: 1200,
      clip: { ...activity(1, 4, 4), last_at: 1300 },
      limit: { ...activity(3, 2, 1), last_at: null },
      recent: { peak_db: 1, peak_at: 1660, sound_s: 0, clip: activity(0, 0, 0), limit: activity(3, 2, 1), comp: null },
    });
    const merged = {
      since: 1000,
      by: "Alice",
      peak_db: 9,
      peak_at: 1200,
      sound_s: 100,
      clip: { ...activity(2, 4, 4), last_at: 1700 },
      limit: { ...activity(3, 5, 5), last_at: 1650 },
      comp: null,
      recent: { peak_db: 2, peak_at: 1650, sound_s: 0, clip: activity(1, 0.2, 0.2), limit: activity(3, 2, 1), comp: null },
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
      "10 s", "20 s", "30 s", "1 min", "2 min", "5 min", "10 min", "15 min", "20 min", "30 min", "45 min", "1 h", "1 min 30 s",
    ]);
  });

  it("words durations", () => {
    const words = [0, 0.4, 9.94, 9.96, 59.4, 59.6, 185, 3599.6, 4320].map(formatDuration);
    expect(words.map((w) => w.replaceAll("\u00a0", " "))).toEqual([
      "0 s", "0.4 s", "9.9 s", "10 s", "59 s", "1 min 00 s", "3 min 05 s", "1 h 00 min", "1 h 12 min",
    ]);
  });

  it("shortens durations for the table", () => {
    const words = [0, 0.4, 9.94, 9.96, 59.6, 185, 3599.6, 4320].map(shortDuration);
    expect(words).toEqual(["0s", "0.4s", "9.9s", "10s", "1m00", "3m05", "1h00", "1h12"]);
  });

  it("rounds percentages, but never a clip down to nothing", () => {
    const percent = (count: number, value: number) =>
      formatPercent({ ...NONE, count, percent: value }).replace("\u00a0", " ");
    expect(percent(0, 0)).toBe("0 %");
    expect(percent(1, 0)).toBe("<1 %");
    expect(percent(3, 0.9)).toBe("<1 %");
    expect(percent(3, 12.4)).toBe("12 %");
    expect(percent(1, 100)).toBe("100 %");
    expect(percentNumber({ ...NONE, count: 3, percent: 12.4 })).toBe("12");
  });

  it("tells what stayed on from what flickered", () => {
    const comp = { ...activity(40, 60, 1), held_percent: 0 };
    expect(stayedOn(comp)).toBe(false);
    expect(formatHeld(comp)).toBe("0\u00a0%");
    const stuck = { ...activity(2, 60, 1.2), held_percent: 0.04 };
    expect(stayedOn(stuck)).toBe(true);
    expect(formatHeld(stuck)).toBe("<1\u00a0%");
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
