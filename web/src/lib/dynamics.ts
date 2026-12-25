// Static curves of the output dynamics (level in → level out, in dBu), for DynamicsGraph. They
// use the textbook soft knee (a parabola centred on the threshold, as wide as the knee); the
// DSP's own knee has not been measured. Attack and release do not show on a static curve.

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

/** Top of the graph: above the highest threshold (+20 dBu), so that its corner shows. */
export const DYN_TOP = 30;

/** Bottom of the graph: −40 dBu, or lower by steps of 20 to keep the thresholds in view. */
export function dynBottom(thresholds: readonly number[]): number {
  return Math.min(-40, Math.floor((Math.min(...thresholds) - 10) / 20) * 20);
}
