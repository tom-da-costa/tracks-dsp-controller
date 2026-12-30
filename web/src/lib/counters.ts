// What the server counted from the meters (issue #68, state/counters.py): highest level, and how
// many times and how long CLIP, LIM and CMP were on, since the last reset and over a sliding
// period. How the UI words it.
import type { Activity, ActivitySinceReset, ChannelCounters, PeriodCounters } from "./types";

/** The lengths offered for the sliding period, in seconds (the server takes 10 s to 1 h). */
export const WINDOWS_S = [10, 20, 30, 60, 120, 300, 600, 900, 1200, 1800, 2700, 3600] as const;

/** Several channels shown as one (a merged link group): the highest value of each, not the sum,
 * since linked channels clip together. The times go with the values they date. */
export function mergeCounters(channels: ChannelCounters[]): ChannelCounters | null {
  const [first, ...rest] = channels;
  return first ? rest.reduce(mergeTwo, first) : null;
}

function mergeTwo(a: ChannelCounters, b: ChannelCounters): ChannelCounters {
  const oldest = b.since < a.since ? b : a;
  return {
    since: oldest.since,
    by: oldest.by,
    ...loudest(a, b),
    sound_s: Math.max(a.sound_s, b.sound_s),
    clip: mergeSinceReset(a.clip, b.clip),
    limit: a.limit && b.limit && mergeSinceReset(a.limit, b.limit),
    comp: a.comp && b.comp && mergeSinceReset(a.comp, b.comp),
    recent: {
      ...loudest(a.recent, b.recent),
      sound_s: Math.max(a.recent.sound_s, b.recent.sound_s),
      clip: mergeActivity(a.recent.clip, b.recent.clip),
      limit: a.recent.limit && b.recent.limit && mergeActivity(a.recent.limit, b.recent.limit),
      comp: a.recent.comp && b.recent.comp && mergeActivity(a.recent.comp, b.recent.comp),
    },
  };
}

type Peak = Pick<PeriodCounters, "peak_db" | "peak_at">;

function loudest(a: Peak, b: Peak): Peak {
  const { peak_db, peak_at } = (b.peak_db ?? -Infinity) > (a.peak_db ?? -Infinity) ? b : a;
  return { peak_db, peak_at };
}

function mergeActivity(a: Activity, b: Activity): Activity {
  return {
    count: Math.max(a.count, b.count),
    percent: Math.max(a.percent, b.percent),
    held_percent: Math.max(a.held_percent, b.held_percent),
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

/** The same, for a table: "0.4s", "42s", "3m05", "1h12". */
export function shortDuration(seconds: number): string {
  if (seconds < 9.95) return `${seconds === 0 ? "0" : seconds.toFixed(1)}s`;
  const s = Math.round(seconds);
  if (s < 60) return `${s}s`;
  const two = (n: number) => String(n).padStart(2, "0");
  if (s < 3600) return `${Math.floor(s / 60)}m${two(s % 60)}`;
  return `${Math.floor(s / 3600)}h${two(Math.floor((s % 3600) / 60))}`;
}

/** On for longer than this at a stretch, in seconds: it stays on, it does not flicker (the same as
 * HELD_S in state/counters.py). */
export const HELD_S = 2;

/** It stayed on at least once; else it only flickered. */
export function stayedOn({ longest_s }: Activity): boolean {
  return longest_s > HELD_S;
}

/** How much of the time an indicator was on: "0 %", "<1 %", "12 %". */
export function formatPercent(activity: Activity): string {
  return `${percentNumber(activity)}\u00a0%`;
}

/** How much of the time it stayed on for more than HELD_S at a stretch. */
export function formatHeld(activity: Activity): string {
  if (!stayedOn(activity)) return "0\u00a0%";
  return formatPercent({ ...activity, percent: activity.held_percent });
}

/** The same without its unit, for a very narrow place. */
export function percentNumber({ count, percent }: Activity): string {
  if (count === 0) return "0";
  return percent < 1 ? "<1" : String(Math.round(percent));
}

/** The number of clips on the CLIP indicator: nothing for 0, four characters at most. */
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
