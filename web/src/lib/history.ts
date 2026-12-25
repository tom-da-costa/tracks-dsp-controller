// The last minutes of every channel's level, for the history graph of the channel page. Fed by
// the meters already received (App), kept in this page's memory only.

import type { Meters } from "./types";

export const HISTORY_WINDOWS_S = [10, 60, 300] as const;
const KEEP_MS = HISTORY_WINDOWS_S[HISTORY_WINDOWS_S.length - 1]! * 1000;
/** No meters for longer than this (the slowest rate is 1 Hz): the curve is cut. */
export const HISTORY_GAP_MS = 2500;

interface Sample {
  at: number; // ms, monotonic
  meters: Meters;
}

/** What acted during a point: the most serious one (clip, then limiter, then compressor). */
export type HistoryMark = "clip" | "limit" | "comp" | null;

export interface HistoryPoint {
  at: number;
  level: number; // dBu, the loudest of the point
  mark: HistoryMark;
}

/** Meter indexes of the channels drawn as one (a merged link group, or a single channel). */
export interface HistoryChannels {
  /** In `levels` and `clip`: inputs, then outputs. */
  meters: readonly number[];
  /** In `comp` and `limit`: outputs only (empty for an input). */
  outputs: readonly number[];
}

const RANK = { clip: 3, limit: 2, comp: 1 } as const;
const rank = (mark: HistoryMark) => (mark ? RANK[mark] : 0);

export class LevelHistory {
  private samples: Sample[] = [];

  push(meters: Meters, at: number): void {
    this.samples.push({ at, meters });
    // Trimmed in blocks, not at every frame.
    if (at - this.samples[0]!.at > KEEP_MS * 1.1) {
      const first = this.samples.findIndex((s) => at - s.at <= KEEP_MS);
      this.samples = this.samples.slice(first);
    }
  }

  clear(): void {
    this.samples = [];
  }

  /** Time of the last meters received, or null. */
  get last(): number | null {
    return this.samples[this.samples.length - 1]?.at ?? null;
  }

  /**
   * The curve of the last `windowMs`, cut into segments where the meters stopped. At most about
   * `columns` points: samples sharing a column are drawn as their loudest one, so that a short
   * peak stays visible. Columns are fixed in time, so the curve scrolls without shimmering.
   */
  segments(channels: HistoryChannels, windowMs: number, columns: number): HistoryPoint[][] {
    const end = this.last;
    if (end === null) return [];
    const width = windowMs / Math.max(1, columns);
    const segments: HistoryPoint[][] = [];
    let current: HistoryPoint[] = [];
    let column = NaN;
    let previous = -Infinity;
    for (const { at, meters } of this.samples) {
      if (end - at > windowMs) continue;
      const level = loudest(meters, channels.meters);
      if (level === null) continue;
      const mark = markOf(meters, channels);
      if (at - previous > HISTORY_GAP_MS) {
        current = [];
        segments.push(current);
        column = NaN;
      }
      previous = at;
      const c = Math.floor(at / width);
      const point = current[current.length - 1];
      if (point && c === column) {
        point.level = Math.max(point.level, level);
        if (rank(mark) > rank(point.mark)) point.mark = mark;
      } else {
        current.push({ at, level, mark });
        column = c;
      }
    }
    return segments;
  }
}

function loudest(meters: Meters, indexes: readonly number[]): number | null {
  let level: number | null = null;
  for (const i of indexes) {
    const v = meters.levels?.[i] ?? null;
    if (v !== null && (level === null || v > level)) level = v;
  }
  return level;
}

function markOf(meters: Meters, { meters: indexes, outputs }: HistoryChannels): HistoryMark {
  if (indexes.some((i) => meters.clip?.[i])) return "clip";
  if (outputs.some((i) => meters.limit?.[i])) return "limit";
  if (outputs.some((i) => meters.comp?.[i])) return "comp";
  return null;
}

export const levelHistory = new LevelHistory();
