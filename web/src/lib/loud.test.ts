import { describe, expect, it } from "vitest";
import { clippedChannels, loudness } from "./loud";
import type { ChannelCounters, Meters } from "./types";

function flags(count: number, ...on: number[]): boolean[] {
  return Array.from({ length: count }, (_, i) => on.includes(i));
}

/** Meters of a DSP 408 (4 inputs, 8 outputs) at a normal level. */
function meters(over: Partial<Meters> = {}): Meters {
  return {
    seq: 1,
    levels: Array(12).fill(-20),
    clip: flags(12),
    limit: flags(8),
    comp: flags(8),
    ...over,
  };
}

describe("DJ light", () => {
  it("is off while nothing acts or clips", () => {
    expect(loudness(meters(), 4)).toEqual({
      clipping: [],
      compressing: [],
      limiting: [],
      lit: false,
    });
  });

  it("lights when an output clips, even with no compressor or limiter acting", () => {
    const loud = loudness(meters({ clip: flags(12, 5) }), 4);
    expect(loud?.lit).toBe(true);
    expect(loud?.clipping).toEqual(["outputs.1"]);
    expect(loud?.compressing).toEqual([]);
    expect(loud?.limiting).toEqual([]);
  });

  it("lights when an input clips", () => {
    const loud = loudness(meters({ clip: flags(12, 0, 3) }), 4);
    expect(loud?.lit).toBe(true);
    expect(loud?.clipping).toEqual(["inputs.0", "inputs.3"]);
  });

  it("lights when an output's compressor or limiter acts", () => {
    const loud = loudness(meters({ comp: flags(8, 0), limit: flags(8, 0, 7) }), 4);
    expect(loud?.lit).toBe(true);
    expect(loud?.compressing).toEqual(["outputs.0"]);
    expect(loud?.limiting).toEqual(["outputs.0", "outputs.7"]);
  });

  it("follows the channel counts of the model", () => {
    // DSP 206: 2 inputs, 6 outputs.
    expect(loudness(meters({ clip: flags(8, 2) }), 2)?.clipping).toEqual(["outputs.0"]);
  });

  it("claims nothing without live meters", () => {
    expect(loudness(null, 4)).toBeNull();
    expect(loudness(meters({ levels: null }), 4)).toBeNull();
    expect(loudness(meters({ limit: null }), 4)).toBeNull();
  });
});

describe("clip counts", () => {
  it("lists the channels that clipped since their reset", () => {
    const counted = (...clips: number[]) => clips.map((count) => ({ clip: { count } }) as ChannelCounters);
    const counters = { inputs: counted(0, 3), outputs: counted(1, 0, 12) };
    expect(clippedChannels(counters)).toEqual([
      { path: "inputs.1", clips: 3 },
      { path: "outputs.0", clips: 1 },
      { path: "outputs.2", clips: 12 },
    ]);
    expect(clippedChannels(null)).toEqual([]);
  });
});
