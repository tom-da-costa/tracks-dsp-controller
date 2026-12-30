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

/** Bottom of a graph that zooms in on what the compressor and the limiter do (channel page of a
 * large screen): 8 to 18 dB under the lowest level they change. Further down, the level is
 * unchanged. `lowest`: that level for each of the two that is on. */
export function dynZoomBottom(lowest: readonly number[]): number {
  return lowest.length ? Math.floor((Math.min(...lowest) - 8) / 10) * 10 : -40;
}
