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
 * - outputs up to just above the higher curve: nothing comes out above it.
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
    const out = Math.max(comp ? chainOut({ comp, limit: null }, right) : -Infinity, limit ?? -Infinity);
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

/** The input level that gives the output level `out`: the DSP only measures the output, after the
 * compressor and the limiter. `open`: on a flat part of the curve, the input is `db` or anything
 * above. Settled levels: attack and release are ignored. */
export function chainIn({ comp, limit }: DynChain, out: number): { db: number; open: boolean } {
  let from = -Infinity; // where the compressor's straight part starts
  let end = Infinity;
  if (comp) {
    from = comp.threshold_db - comp.knee_db / 2;
    end = comp.threshold_db + comp.knee_db / 2;
  }
  const before = (level: number): number => {
    if (!comp || level <= from) return level;
    const corner = chainOut({ comp, limit: null }, end);
    if (level >= corner) return comp.slope > 0 ? end + (level - corner) / comp.slope : end;
    let [low, high] = [from, end];
    for (let i = 0; i < 20; i++) {
      const middle = (low + high) / 2;
      if (chainOut({ comp, limit: null }, middle) < level) low = middle;
      else high = middle;
    }
    return high;
  };
  const flat = comp && comp.slope <= FLAT_SLOPE ? chainOut({ comp, limit: null }, end) : Infinity;
  if (flat <= (limit ?? Infinity) && out >= flat - FLAT_MARGIN) return { db: end, open: true };
  if (limit !== null && out >= limit - FLAT_MARGIN) return { db: before(limit), open: true };
  return { db: before(out), open: false };
}
