// What the server counted from the meters (issue #68, state/counters.py): highest level, and how
// many times and how long CLIP, LIM and CMP were on, since the last reset and over a sliding
// period. How the UI words it.
import type { Activity, ActivitySinceReset, ChannelCounters } from "./types";

/** The lengths offered for the sliding period, in seconds (the server takes 1 min to 1 h). */
export const WINDOWS_S = [60, 120, 300, 600, 900, 1200, 1800, 2700, 3600] as const;

/** Several channels shown as one (a merged link group): the highest value of each, not the sum,
 * since linked channels clip together. The times go with the values they date. */
export function mergeCounters(channels: ChannelCounters[]): ChannelCounters | null {
  const [first, ...rest] = channels;
  return first ? rest.reduce(mergeTwo, first) : null;
}

function mergeTwo(a: ChannelCounters, b: ChannelCounters): ChannelCounters {
  const oldest = b.since < a.since ? b : a;
  const loudest = (b.peak_db ?? -Infinity) > (a.peak_db ?? -Infinity) ? b : a;
  return {
    since: oldest.since,
    by: oldest.by,
    peak_db: loudest.peak_db,
    peak_at: loudest.peak_at,
    clip: mergeSinceReset(a.clip, b.clip),
    limit: a.limit && b.limit && mergeSinceReset(a.limit, b.limit),
    comp: a.comp && b.comp && mergeSinceReset(a.comp, b.comp),
    recent: {
      clip: mergeActivity(a.recent.clip, b.recent.clip),
      limit: a.recent.limit && b.recent.limit && mergeActivity(a.recent.limit, b.recent.limit),
      comp: a.recent.comp && b.recent.comp && mergeActivity(a.recent.comp, b.recent.comp),
    },
  };
}

function mergeActivity(a: Activity, b: Activity): Activity {
  return {
    count: Math.max(a.count, b.count),
    total_s: Math.max(a.total_s, b.total_s),
    longest_s: Math.max(a.longest_s, b.longest_s),
  };
}

function mergeSinceReset(a: ActivitySinceReset, b: ActivitySinceReset): ActivitySinceReset {
  const last = Math.max(a.last_at ?? 0, b.last_at ?? 0);
  return { ...mergeActivity(a, b), last_at: last || null };
}

/** The length of the sliding period: "10 min", "1 h". */
export function windowLabel(seconds: number): string {
  if (seconds % 3600 === 0) return `${seconds / 3600}\u00a0h`;
  return seconds % 60 === 0 ? `${seconds / 60}\u00a0min` : formatDuration(seconds);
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
