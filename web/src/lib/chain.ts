// The signal path of one channel, block by block, for the row at the top of its page
// (SignalChain.svelte). The order is the block diagram's of the manual (docs/PROTOCOL.md §8).

import { type TextKey, tn } from "./i18n/index.svelte";
import type { Param } from "./nav.svelte";
import { usesGain } from "./response";
import { formatDb } from "./scale";
import { activeThresholds, crossoverText, delayText, thresholdText } from "./summary";
import type { Channel, InputChannel, OutputChannel, Profile } from "./types";

export type BlockKey =
  | "matrix"
  | "gain"
  | "gate"
  | "mute"
  | "filters"
  | "geq"
  | "eq"
  | "phase"
  | "delay"
  | "comp"
  | "limit";

const INPUT_CHAIN = [
  "gain",
  "gate",
  "mute",
  "filters",
  "geq",
  "eq",
  "phase",
  "delay",
  "matrix",
] as const satisfies readonly BlockKey[];
const OUTPUT_CHAIN = [
  "matrix",
  "filters",
  "eq",
  "gain",
  "mute",
  "comp",
  "limit",
  "phase",
  "delay",
] as const satisfies readonly BlockKey[];

const LABELS = {
  gain: "param.gain",
  gate: "param.gate",
  mute: "common.mute",
  filters: "param.filters",
  geq: "param.geq",
  eq: "param.eq",
  phase: "channel.phase",
  delay: "param.delay",
  comp: "param.comp",
  limit: "param.limit",
} as const satisfies Record<Exclude<BlockKey, "matrix">, TextKey>;

/** The sub-tab of Params where each block is set: mute and phase are on the strips of Gain. */
export const BLOCK_PARAM: Record<BlockKey, Param> = {
  matrix: "matrix",
  gain: "gain",
  gate: "gate",
  mute: "gain",
  filters: "filters",
  geq: "geq",
  eq: "eq",
  phase: "gain",
  delay: "delay",
  comp: "comp",
  limit: "limit",
};

export interface Block {
  key: BlockKey;
  label: TextKey;
  /** It changes the signal (or, for the routing, something is connected). */
  on: boolean;
  /** Its main setting, "" when it is off or has nothing more to say. */
  text: string;
}

export interface ChainContext {
  profile: Pick<Profile, "peq_types" | "ratios">;
  /** The bottom of the gate's threshold range (dBu): a gate set there never closes. */
  gateOff: number;
  /** What the matrix connects the channel to: short names, "" for nothing (routedText). */
  routed: string;
}

/** Short names in a row, runs of three or more shortened: "A+C", "1–4+7". */
export function routedText(indexes: readonly number[], name: (index: number) => string): string {
  const parts: string[] = [];
  for (let i = 0; i < indexes.length; ) {
    let end = i;
    while (indexes[end + 1] === indexes[end]! + 1) end++;
    if (end - i >= 2) {
      parts.push(`${name(indexes[i]!)}–${name(indexes[end]!)}`);
      i = end + 1;
    } else {
      parts.push(name(indexes[i]!));
      i++;
    }
  }
  return parts.join("+");
}

/** The bands of the parametric EQ that do something: on, and not a peak or shelf at 0 dB. */
function activeBands(channel: Channel, types: readonly string[]): number {
  if (channel.peq_bypass) return 0;
  return channel.peq.filter(
    (b) => !b.bypass && (b.gain_db !== 0 || !usesGain(types[b.type] ?? "Peak")),
  ).length;
}

/** The blocks an input goes through up to the outputs, or an output from its inputs on. */
export function channelChain(channel: InputChannel | OutputChannel, ctx: ChainContext): Block[] {
  const output = "limiter" in channel ? channel : undefined;
  const input = "limiter" in channel ? undefined : channel;
  const thresholds = activeThresholds(output);
  const bands = (n: number) => (n ? tn("chain.bands", n) : "");
  /** The text of a block that is on; null when it is off. */
  const text = (key: BlockKey): string | null => {
    switch (key) {
      case "matrix":
        return ctx.routed || null;
      case "gain":
        return channel.gain_db === 0 ? null : `${formatDb(channel.gain_db)} dB`;
      case "gate":
        return input && input.gate.threshold_db > ctx.gateOff
          ? `${thresholdText(input.gate.threshold_db)} dBu`
          : null;
      case "mute":
        return channel.mute ? "" : null;
      case "filters":
        return crossoverText(channel.crossover);
      case "geq":
        return bands(input?.geq.filter((g) => g !== 0).length ?? 0) || null;
      case "eq":
        return bands(activeBands(channel, ctx.profile.peq_types)) || null;
      case "phase":
        return channel.phase ? "180°" : null;
      case "delay":
        return channel.delay_ms > 0 ? `${delayText(channel.delay_ms)} ms` : null;
      case "comp":
        return output && thresholds.comp !== null
          ? `${thresholdText(thresholds.comp)} dBu · ${ctx.profile.ratios[output.compressor.ratio] ?? ""}`
          : null;
      case "limit":
        return thresholds.limit === null ? null : `${thresholdText(thresholds.limit)} dBu`;
    }
  };
  return (output ? OUTPUT_CHAIN : INPUT_CHAIN).map((key) => {
    const label = key === "matrix" ? (output ? "link.inputs" : "link.outputs") : LABELS[key];
    const value = text(key);
    return { key, label, on: value !== null, text: value ?? "" };
  });
}
