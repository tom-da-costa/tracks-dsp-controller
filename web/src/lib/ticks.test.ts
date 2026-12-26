import { describe, expect, it } from "vitest";
import { faderTicks, sliderTicks, type Tick } from "./ticks";

const texts = (ticks: Tick[]) => ticks.map((t) => t.text).filter(Boolean);
const values = (ticks: Tick[]) => ticks.map((t) => t.value);

describe("sliderTicks", () => {
  it("numbers round values of a linear scale, with marks between them", () => {
    const ticks = sliderTicks(-12, 12, "lin", 300, { signed: true });
    expect(texts(ticks)).toEqual(["-10", "-5", "0", "+5", "+10"]);
    expect(values(ticks)).toEqual(Array.from({ length: 25 }, (_, i) => i - 12));
    expect(ticks.find((t) => t.value === 0)).toEqual({ value: 0, pos: 0.5, major: true, text: "0" });
  });

  it("starts on a multiple of the step when the range does not", () => {
    expect(texts(sliderTicks(-60, 12, "lin", 200))).toEqual(["-60", "-40", "-20", "0"]);
    expect(texts(sliderTicks(0, 2, "lin", 200))).toEqual(["0", "0.5", "1", "1.5", "2"]);
  });

  it("numbers the decades of a log scale, then 2 and 5 when there is room", () => {
    const [min, max] = [19.7, 20160];
    expect(texts(sliderTicks(min, max, "log", 200))).toEqual(["100", "1k", "10k"]);
    expect(texts(sliderTicks(min, max, "log", 600))).toEqual(
      ["20", "50", "100", "200", "500", "1k", "2k", "5k", "10k", "20k"],
    );
    expect(texts(sliderTicks(1, 3000, "log", 200))).toEqual(["1", "10", "100", "1000"]);
    expect(texts(sliderTicks(0.4, 128, "log", 200))).toEqual(["1", "10", "100"]);
  });

  it.each([
    [-90, 20, "lin"],
    [0, 12, "lin"],
    [0, 680, "lin"],
    [19.7, 20160, "log"],
    [0.4, 128, "log"],
    [10, 3000, "log"],
  ] as const)("%d to %d (%s): inside the track, numbers never too close", (min, max, scale) => {
    for (const vertical of [false, true]) {
      for (const length of [40, 90, 150, 300, 900]) {
        const ticks = sliderTicks(min, max, scale, length, { vertical });
        expect(ticks.length).toBeLessThan(length / 2);
        for (const { value } of ticks) {
          expect(value).toBeGreaterThanOrEqual(min);
          expect(value).toBeLessThanOrEqual(max);
        }
        const at = ticks.filter((t) => t.text).map((t) => t.pos * length);
        at.slice(1).forEach((p, i) => expect(p - at[i]!).toBeGreaterThanOrEqual(vertical ? 19.9 : 37.9));
      }
    }
  });

  it("draws nothing before the track is measured", () => {
    expect(sliderTicks(0, 10, "lin", 0)).toEqual([]);
    expect(faderTicks(0)).toEqual([]);
  });
});

describe("faderTicks", () => {
  it("numbers fewer marks on a shorter fader", () => {
    expect(texts(faderTicks(200))).toEqual(
      ["+12", "+6", "0", "-10", "-20", "-30", "-40", "-50", "-∞"],
    );
    expect(texts(faderTicks(120))).toEqual(["+12", "0", "-20", "-40", "-∞"]);
    expect(texts(faderTicks(32))).toEqual(["0"]);
  });
});
