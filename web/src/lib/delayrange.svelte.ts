// Range of the delay sliders (Params › Delay, the channel page and All-in-one), remembered in
// this browser. The DSP goes up to 680 ms while aligning speakers takes a few ms: the slider
// covers a short range picked here, or one that follows the delays set ("auto"). Display only:
// − / + and a typed value reach the DSP's whole range.

const STORAGE_KEY = "dsp408.delayRange";
const UNIT_KEY = "dsp408.delayUnit";

/** Ranges offered, in ms; the DSP's own maximum is added to them. */
export const DELAY_RANGES = [2, 10, 50, 200] as const;
/** Ranges "auto" picks from, up to the DSP's maximum. */
const AUTO_RANGES = [2, 5, 10, 20, 50, 100, 200, 500];

/** "max" = the DSP's whole range. */
export type DelayRangeChoice = "auto" | "max" | (typeof DELAY_RANGES)[number];
export type DelayUnit = "ms" | "m";

/** The choice named by a chip's key or a saved value; "auto" when it is unknown. */
export function parseRange(text: string | null): DelayRangeChoice {
  if (text === "max") return "max";
  return DELAY_RANGES.find((ms) => String(ms) === text) ?? "auto";
}

/** The shortest range that shows every delay with some room to increase it. */
export function autoRange(delaysMs: readonly number[], maxMs: number): number {
  const longest = Math.max(0, ...delaysMs);
  return Math.min(maxMs, AUTO_RANGES.find((ms) => longest <= ms * 0.8) ?? maxMs);
}

/** Graduations from 0 to `max`, at most 6 of them, on a 1-2-5 step. */
export function delayTicks(max: number): number[] {
  if (!(max > 0)) return [0];
  const power = 10 ** Math.floor(Math.log10(max / 5));
  const step = [1, 2, 5, 10].map((n) => n * power).find((s) => max / s <= 5 + 1e-9)!;
  return Array.from({ length: Math.floor(max / step + 1e-9) + 1 }, (_, i) =>
    Number((i * step).toFixed(6)),
  );
}

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // not persisted: fine
  }
}

class DelayRange {
  choice = $state<DelayRangeChoice>(parseRange(read(STORAGE_KEY)));
  /** Unit of the values in Params › Delay. */
  unit = $state<DelayUnit>(read(UNIT_KEY) === "m" ? "m" : "ms");

  set(choice: DelayRangeChoice): void {
    this.choice = choice;
    write(STORAGE_KEY, String(choice));
  }

  setUnit(unit: DelayUnit): void {
    this.unit = unit;
    write(UNIT_KEY, unit);
  }

  /** End of the sliders in ms, for the delays they show. */
  resolve(delaysMs: readonly number[], maxMs: number): number {
    if (this.choice === "auto") return autoRange(delaysMs, maxMs);
    return this.choice === "max" ? maxMs : Math.min(maxMs, this.choice);
  }
}

export const delayRange = new DelayRange();
