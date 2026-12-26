// Short texts of a channel's main settings, for the top of the Live strips (a strip can be as
// narrow as 60 px).

import type { Compressor, Crossover, Limiter } from "./types";

/** A frequency in as few characters as possible: "80", "1.6k", "20k". */
export function shortHz(hz: number): string {
  // 999.6 Hz rounds to 1000: written as "1k".
  if (Math.round(hz) < 1000) return `${Math.round(hz)}`;
  const k = hz / 1000;
  return `${Number(k.toFixed(k >= 10 ? 0 : 1))}k`;
}

/** The band a channel passes: "80→200" (high-pass → low-pass), "80→" or "→200" with one filter
 * on, null with none. */
export function crossoverText({ hpf, lpf }: Crossover): string | null {
  if (!hpf.enabled && !lpf.enabled) return null;
  return `${hpf.enabled ? shortHz(hpf.freq_hz) : ""}→${lpf.enabled ? shortHz(lpf.freq_hz) : ""}`;
}

/** A threshold in dBu, without a needless decimal: "+3", "-6.5". */
export function thresholdText(dbu: number): string {
  const v = Number(dbu.toFixed(1));
  return v > 0 ? `+${v}` : `${v === 0 ? 0 : v}`;
}

/** The compressor's threshold, or null when it does nothing (ratio 1:1, the first one). */
export function compThreshold(compressor: Compressor): number | null {
  return compressor.ratio > 0 ? compressor.threshold_db : null;
}

/** The top of the threshold range (dBu): a compressor or a limiter set there counts as off. */
export const THRESHOLD_OFF = 20;

/** The thresholds to mark on the meters and the level history: null for a compressor that is off
 * (at 1:1, or its threshold at the top) and for a limiter that is off (its threshold at the top). */
export function activeThresholds(
  output: { compressor: Compressor; limiter: Limiter } | undefined,
): { comp: number | null; limit: number | null } {
  const on = (db: number | null | undefined) =>
    db === null || db === undefined || db >= THRESHOLD_OFF ? null : db;
  return {
    comp: on(output && compThreshold(output.compressor)),
    limit: on(output?.limiter.threshold_db),
  };
}

/** A delay in ms: "0", "3.42", "123.4". */
export function delayText(ms: number): string {
  if (ms === 0) return "0";
  return ms.toFixed(ms >= 100 ? 1 : 2);
}
