// Static curves of the dynamics (level in → level out, in dBu), for DynamicsGraph. The output
// compressor and limiter use the textbook soft knee (a parabola centred on the threshold, as wide
// as the knee); the DSP's own knee has not been measured. The input gate lets nothing out below
// its threshold: the DSP has no depth setting, and what a closed gate still lets through has not
// been measured. Attack, hold and release do not show on a static curve.

import type { Compressor } from "./types";

/** Slope above the threshold: 1 for "1:1", 0.25 for "1:4", 0 for "Limit". */
export function ratioSlope(name: string | undefined): number {
  if (name === undefined) return 1; // unknown ratio: draw no compression rather than a wrong one
  const match = /^([\d.]+):([\d.]+)$/.exec(name);
  if (!match) return 0;
  const [a, b] = [Number(match[1]), Number(match[2])];
  return Math.min(a, b) / Math.max(a, b);
}

/** Output level of a compressor for the input level `db`. */
export function compress(db: number, threshold: number, slope: number, knee = 0): number {
  const over = db - threshold;
  if (over <= -knee / 2) return db;
  if (over >= knee / 2) return threshold + over * slope;
  return db + ((slope - 1) * (over + knee / 2) ** 2) / (2 * knee);
}

/** Points [in, out] of a compressor's curve from `min` to `max`: its corners and, inside the
 * knee, enough points to look round. */
export function compressorCurve(
  { threshold_db, knee_db }: Pick<Compressor, "threshold_db" | "knee_db">,
  slope: number,
  min: number,
  max: number,
): [number, number][] {
  const from = threshold_db - knee_db / 2;
  const count = knee_db > 0 ? 16 : 0;
  const inside = Array.from({ length: count + 1 }, (_, i) => from + (count ? (i / count) * knee_db : 0));
  return [min, ...inside.filter((db) => db > min && db < max), max].map((db) => [
    db,
    compress(db, threshold_db, slope, knee_db),
  ]);
}

/** Points [in, out] of a noise gate's curve from `min` to `max`: closed (at the bottom of the graph)
 * up to the threshold, then unchanged. */
export function gateCurve(threshold: number, min: number, max: number): [number, number][] {
  return [
    [min, min],
    [threshold, min],
    [threshold, threshold],
    [max, max],
  ];
}

/** Bottom of the gate's graph, below its lowest threshold (−90 dBu). Fixed, so that the gates of
 * several inputs compare side by side. */
export const GATE_BOTTOM = -100;

/** Top of the graph: above the highest threshold (+20 dBu), so that its corner shows. */
export const DYN_TOP = 30;

/** Bottom of the graph: −40 dBu, or lower by steps of 20 to keep the thresholds in view. */
export function dynBottom(thresholds: readonly number[]): number {
  return Math.min(-40, Math.floor((Math.min(...thresholds) - 10) / 20) * 20);
}

/** What an output does to a level: its compressor, then its limiter; null for one that is off. */
export interface DynChain {
  comp: { threshold_db: number; knee_db: number; slope: number } | null;
  limit: number | null;
}

/** Output level of the two in a row for the input level `db`. */
export function chainOut({ comp, limit }: DynChain, db: number): number {
  const out = comp ? compress(db, comp.threshold_db, comp.slope, comp.knee_db) : db;
  return limit === null ? out : Math.min(out, limit);
}

export interface DynZoom {
  /** Lowest level of both axes. */
  bottom: number;
  /** Where the zoom starts: below, the scale is tighter. */
  zoom: number;
  /** Highest input and highest output. */
  right: number;
  top: number;
  /** Share of each axis below `zoom`. */
  lowX: number;
  lowY: number;
}

/** Scale of the graph of the two (channel page of a large screen), which zooms in on what they do:
 * - from 8 to 18 dB under the lowest level they change;
 * - inputs up to full scale (+20 dBu), or above when a corner is close to it;
 * - outputs up to just above the higher curve, with 10 dB for what a compressor's attack lets
 *   through when no limiter stops it.
 * Below, where the level is unchanged, 40 dB more in a fifth of the width, to follow the signal.
 * Their share of the height is such that the line "out = in" stays straight across both parts: a
 * bend there would look like a compression. */
export function dynZoom({ comp, limit }: DynChain): DynZoom {
  const lowest = Math.min(comp ? comp.threshold_db - comp.knee_db / 2 : Infinity, limit ?? Infinity);
  const highest = Math.max(comp ? comp.threshold_db + comp.knee_db / 2 : -Infinity, limit ?? -Infinity);
  const zoom = lowest === Infinity ? -40 : Math.floor((lowest - 8) / 10) * 10;
  const right = highest > 10 ? DYN_TOP : 20;
  let top = right;
  if (comp || limit !== null) {
    const out = Math.max(
      comp ? chainOut({ comp, limit: null }, right) : -Infinity,
      limit ?? (comp ? comp.threshold_db + 7 : -Infinity),
    );
    // Not flatter than 1:2, for very low thresholds.
    top = Math.min(right, Math.max(Math.ceil((out + 3) / 5) * 5, zoom + (right - zoom) / 2));
  }
  const low = Math.min(40, Math.max(0, zoom + 100)); // nothing to follow under −100 dBu
  const lowX = low / 200;
  const odds = (lowX / (1 - lowX)) * ((right - zoom) / (top - zoom));
  return { bottom: zoom - low, zoom, right, top, lowX, lowY: odds / (1 + odds) };
}

/** Position (0–1) of a level on an axis of `dynZoom` that ends at `max`. */
export function zoomPos(db: number, { bottom, zoom }: DynZoom, max: number, low: number): number {
  const pos =
    db < zoom ? (low * (db - bottom)) / (zoom - bottom) : low + ((1 - low) * (db - zoom)) / (max - zoom);
  return Math.min(1, Math.max(0, pos));
}

/** From this slope down (1:10), the output hardly tells the input: 1 dB of error on the meter would
 * be 10 dB or more. */
const FLAT_SLOPE = 0.1;
/** How close to a flat part of the curve (dB) a meter counts as on it. */
const FLAT_MARGIN = 0.5;

/** Where the signal is on the graph, from the output's meter: the DSP does not measure the level
 * before the compressor and the limiter. */
export interface DynPoint {
  in: number;
  out: number;
  /** The input is `in` or anything above. */
  open: boolean;
}

/** The point of the output level `level`, on a graph that ends at the input `right`:
 * - on the curve, at the input that gives this level;
 * - where the curve is flat, at its corner: any input above gives the same;
 * - above the curve (the attack lets a level through before reducing it), on the line "out = in":
 *   the input is at least the output. */
export function chainPoint(chain: DynChain, level: number, right: number): DynPoint {
  const { comp, limit } = chain;
  const from = comp ? comp.threshold_db - comp.knee_db / 2 : Infinity;
  const end = comp ? comp.threshold_db + comp.knee_db / 2 : Infinity;
  const compOut = (db: number) => chainOut({ comp, limit: null }, db);
  /** The input for which the compressor alone lets `out` through. */
  const before = (out: number): number => {
    if (!comp || out <= from) return out;
    const corner = compOut(end);
    if (out >= corner) return comp.slope > 0 ? end + (out - corner) / comp.slope : end;
    let [low, high] = [from, end];
    for (let i = 0; i < 20; i++) {
      const middle = (low + high) / 2;
      if (compOut(middle) < out) low = middle;
      else high = middle;
    }
    return high;
  };
  const compFlat = comp && comp.slope <= FLAT_SLOPE ? compOut(end) : Infinity;
  const flat = Math.min(compFlat, limit ?? Infinity);
  if (level > flat + FLAT_MARGIN) return { in: level, out: level, open: true };
  if (level >= flat - FLAT_MARGIN) {
    const corner = compFlat <= (limit ?? Infinity) ? end : before(flat);
    return { in: corner, out: chainOut(chain, corner), open: true };
  }
  const db = before(level);
  // More than full scale at the input: the compressor has not taken hold yet either.
  return db > right ? { in: level, out: level, open: true } : { in: db, out: level, open: false };
}
