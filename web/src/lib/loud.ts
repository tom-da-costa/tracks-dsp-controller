// What the "DJ light" tab shows: whether the system is too loud, and which channels say so.
import type { Counters, Meters } from "./types";

/** The channels concerned, by path ("outputs.3"). */
export interface Loudness {
  clipping: string[];
  compressing: string[];
  limiting: string[];
  /** Too loud: an output's compressor or limiter acts, or an input or output clips. */
  lit: boolean;
}

/** Null without live meters (server or DSP unreachable): it must not claim that all is fine. */
export function loudness(meters: Meters | null, inputCount: number): Loudness | null {
  if (!meters?.levels || !meters.limit || !meters.comp || !meters.clip) return null;
  const lit = (flags: boolean[]) => flags.flatMap((on, i) => (on ? [i] : []));
  const output = (i: number) => `outputs.${i}`;
  // One flag per channel, inputs first; the compressors and limiters are those of the outputs.
  const clipping = lit(meters.clip).map((i) =>
    i < inputCount ? `inputs.${i}` : output(i - inputCount),
  );
  const compressing = lit(meters.comp).map(output);
  const limiting = lit(meters.limit).map(output);
  return {
    clipping,
    compressing,
    limiting,
    lit: clipping.length + compressing.length + limiting.length > 0,
  };
}

/** The channels that clipped since their last reset, and how many times. */
export function clippedChannels(counters: Counters | null): { path: string; clips: number }[] {
  return (["inputs", "outputs"] as const).flatMap((side) =>
    (counters?.[side] ?? []).flatMap(({ clip }, i) =>
      clip.count > 0 ? [{ path: `${side}.${i}`, clips: clip.count }] : [],
    ),
  );
}
