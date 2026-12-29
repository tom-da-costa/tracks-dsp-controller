// What the server counted from the meters since the last reset (issue #68): highest level, clips,
// time spent limiting and compressing (state/counters.py). How the UI words it.
import type { ChannelCounters } from "./types";

/** Several channels shown as one (a merged link group): the highest value of each, not the sum,
 * since linked channels clip together. The times go with the values they date. */
export function mergeCounters(channels: ChannelCounters[]): ChannelCounters | null {
  const [first, ...rest] = channels;
  if (!first) return null;
  const merged = { ...first };
  for (const c of rest) {
    if (c.since < merged.since) [merged.since, merged.by] = [c.since, c.by];
    if (c.peak_db !== null && (merged.peak_db === null || c.peak_db > merged.peak_db))
      [merged.peak_db, merged.peak_at] = [c.peak_db, c.peak_at];
    merged.clips = Math.max(merged.clips, c.clips);
    merged.clip_s = Math.max(merged.clip_s, c.clip_s);
    merged.clip_max_s = Math.max(merged.clip_max_s, c.clip_max_s);
    merged.clip_at = highest(merged.clip_at, c.clip_at);
    merged.limit_s = highest(merged.limit_s, c.limit_s);
    merged.limit_max_s = highest(merged.limit_max_s, c.limit_max_s);
    merged.comp_s = highest(merged.comp_s, c.comp_s);
    merged.comp_max_s = highest(merged.comp_max_s, c.comp_max_s);
  }
  return merged;
}

function highest(a: number | null, b: number | null): number | null {
  return a === null ? b : b === null ? a : Math.max(a, b);
}

/** "0.4 s", "42 s", "3 min 05 s", "1 h 12 min": a line can only break between the two units. */
export function formatDuration(seconds: number): string {
  if (seconds < 9.95) return `${seconds === 0 ? "0" : seconds.toFixed(1)}\u00a0s`;
  const s = Math.round(seconds);
  if (s < 60) return `${s}\u00a0s`;
  if (s < 3600) return `${Math.floor(s / 60)}\u00a0min ${String(s % 60).padStart(2, "0")}\u00a0s`;
  const minutes = Math.floor(s / 60);
  return `${Math.floor(minutes / 60)}\u00a0h ${String(minutes % 60).padStart(2, "0")}\u00a0min`;
}

/** The number of clips on a small indicator: nothing for 0, four characters at most. */
export function clipCount(clips: number): string {
  return clips === 0 ? "" : clips > 999 ? "999+" : String(clips);
}

/** A Unix time as "21:04", with its date when it is not today's. */
export function formatTime(at: number, locale: string, now = new Date()): string {
  const date = new Date(at * 1000);
  const time = { hour: "2-digit", minute: "2-digit" } as const;
  return date.toDateString() === now.toDateString()
    ? date.toLocaleTimeString(locale, time)
    : date.toLocaleString(locale, { day: "numeric", month: "short", ...time });
}
