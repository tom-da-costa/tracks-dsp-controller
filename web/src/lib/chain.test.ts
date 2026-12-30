import { describe, expect, it, vi } from "vitest";
import { BLOCK_PARAM, type BlockKey, channelChain, routedText } from "./chain";
import type { InputChannel, OutputChannel } from "./types";

const flat = { freq_hz: 1000, gain_db: 0, q: 3, type: 0, bypass: false };
const neutral = {
  index: 0,
  name: "",
  gain_db: 0,
  mute: false,
  phase: false,
  peq: [flat, flat, flat],
  peq_bypass: false,
  crossover: {
    hpf: { freq_hz: 91, slope: 1, enabled: false },
    lpf: { freq_hz: 1600, slope: 1, enabled: false },
  },
  delay_ms: 0,
  linked: [],
};
const input: InputChannel = {
  ...neutral,
  geq: [0, 0, 0],
  gate: { attack_ms: 1, release_ms: 10, hold_ms: 10, threshold_db: -90 },
};
const output: OutputChannel = {
  ...neutral,
  matrix: [true, false, true, false],
  crosspoints_db: [0, 0, 0, 0],
  compressor: { ratio: 0, attack_ms: 1, release_ms: 10, knee_db: 0, threshold_db: -2 },
  limiter: { attack_ms: 1, release_ms: 10, threshold_db: 20 },
};
const ctx = {
  profile: { peq_types: ["Peak", "Low shelf", "Low pass"], ratios: ["1:1", "4:1"] },
  gateOff: -90,
  routed: "A+C",
};
const lit = (channel: InputChannel | OutputChannel, routed = "") =>
  Object.fromEntries(
    channelChain(channel, { ...ctx, routed })
      .filter((b) => b.on)
      .map((b) => [b.key, b.text]),
  ) as Partial<Record<BlockKey, string>>;

describe("signal path of a channel", () => {
  it("follows the manual's block diagram", () => {
    expect(channelChain(input, ctx).map((b) => b.key)).toEqual([
      "gain", "gate", "mute", "filters", "geq", "eq", "phase", "delay", "matrix",
    ]); // prettier-ignore
    expect(channelChain(output, ctx).map((b) => b.key)).toEqual([
      "matrix", "filters", "eq", "gain", "mute", "comp", "limit", "phase", "delay",
    ]); // prettier-ignore
  });

  it("leads to settings that exist on that side of the DSP", async () => {
    vi.stubGlobal("location", { hash: "" });
    const { PARAM_SCOPE } = await import("./nav.svelte");
    for (const [channel, side] of [[input, "inputs"], [output, "outputs"]] as const) {
      for (const { key } of channelChain(channel, ctx)) {
        if (key === "matrix") continue; // an input's routing is set on the outputs' side
        expect([side, "all"]).toContain(PARAM_SCOPE[BLOCK_PARAM[key]]);
      }
    }
  });

  it("lights nothing on a neutral channel but its routing", () => {
    expect(lit(input)).toEqual({});
    expect(lit(output, "A+C")).toEqual({ matrix: "A+C" });
  });

  it("lights the blocks that act, with their main setting", () => {
    expect(
      lit({
        ...output,
        gain_db: -3,
        mute: true,
        phase: true,
        delay_ms: 3.417,
        crossover: {
          hpf: { ...output.crossover.hpf, enabled: true },
          lpf: { ...output.crossover.lpf, enabled: true },
        },
        compressor: { ...output.compressor, ratio: 1 },
        limiter: { ...output.limiter, threshold_db: 3 },
      }),
    ).toEqual({
      filters: "91→1.6k",
      gain: "-3.0 dB",
      mute: "",
      comp: "-2 dBu · 4:1",
      limit: "+3 dBu",
      phase: "180°",
      delay: "3.42 ms",
    });
    expect(
      lit({ ...input, geq: [0, 2, 0], gate: { ...input.gate, threshold_db: -60 } }),
    ).toEqual({ gate: "-60 dBu", geq: "1 band" });
  });

  it("counts the EQ bands that do something", () => {
    const peq = [
      { ...flat, gain_db: 3 },
      { ...flat, gain_db: 3, bypass: true },
      { ...flat, type: 2 }, // a low-pass has no gain
    ];
    expect(lit({ ...output, peq })).toEqual({ eq: "2 bands" });
    expect(lit({ ...output, peq, peq_bypass: true })).toEqual({});
  });

  it("shortens the runs of a routing", () => {
    const n = (i: number) => String(i + 1);
    expect(routedText([], n)).toBe("");
    expect(routedText([0, 2], n)).toBe("1+3");
    expect(routedText([0, 1, 3, 4, 5, 7], n)).toBe("1+2+4–6+8");
    expect(routedText([0, 1, 2, 3, 4, 5, 6, 7], n)).toBe("1–8");
  });
});
