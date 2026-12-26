import { describe, expect, it } from "vitest";
import { activeThresholds, compThreshold, crossoverText, delayText, shortHz, thresholdText } from "./summary";

const xo = (hpf: number | null, lpf: number | null) => ({
  hpf: { freq_hz: hpf ?? 20, slope: 1, enabled: hpf !== null },
  lpf: { freq_hz: lpf ?? 20000, slope: 1, enabled: lpf !== null },
});

describe("summary of a channel", () => {
  it("writes frequencies short", () => {
    expect([19.7, 80.2, 999.4, 999.6, 1600, 1649, 9960, 20160].map(shortHz)).toEqual([
      "20", "80", "999", "1k", "1.6k", "1.6k", "10k", "20k",
    ]); // prettier-ignore
  });

  it("writes the crossover as a band, open where a filter is off", () => {
    expect(crossoverText(xo(80, 200))).toBe("80→200");
    expect(crossoverText(xo(1600, null))).toBe("1.6k→");
    expect(crossoverText(xo(null, 95))).toBe("→95");
    expect(crossoverText(xo(null, null))).toBeNull();
  });

  it("writes thresholds, none for a compressor at 1:1", () => {
    const comp = { ratio: 3, attack_ms: 1, release_ms: 10, knee_db: 0, threshold_db: -6 };
    expect(compThreshold(comp)).toBe(-6);
    expect(compThreshold({ ...comp, ratio: 0 })).toBeNull();
    expect([-6, 3.5, 0, -0.04].map(thresholdText)).toEqual(["-6", "+3.5", "0", "0"]);
  });

  it("marks no threshold for a compressor or a limiter that is off", () => {
    const output = (ratio: number, comp: number, limit: number) => ({
      compressor: { ratio, attack_ms: 1, release_ms: 10, knee_db: 0, threshold_db: comp },
      limiter: { attack_ms: 1, release_ms: 10, threshold_db: limit },
    });
    expect(activeThresholds(output(3, -6, 3))).toEqual({ comp: -6, limit: 3 });
    expect(activeThresholds(output(3, 19.5, 19.5))).toEqual({ comp: 19.5, limit: 19.5 });
    expect(activeThresholds(output(3, 20, 3))).toEqual({ comp: null, limit: 3 });
    expect(activeThresholds(output(0, -6, 20))).toEqual({ comp: null, limit: null });
    expect(activeThresholds(undefined)).toEqual({ comp: null, limit: null }); // an input
  });

  it("writes delays", () => {
    expect([0, 0.0104, 3.417, 123.44].map(delayText)).toEqual(["0", "0.01", "3.42", "123.4"]);
  });
});
