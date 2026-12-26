// Graduations of the sliders and faders: marks, some with a number, as dense as the length of
// the track (in px) allows.

import { dbToPos, formatDb, GAIN_MIN, type Scale, toPos } from "./scale";

export interface Tick {
  value: number;
  /** Position on the track, 0 to 1. */
  pos: number;
  /** A longer mark. */
  major: boolean;
  /** Number beside the mark; "" for none. */
  text: string;
}

interface Gaps {
  mark: number;
  number: number;
}

// Least room between two marks and between two numbers, in px along the track.
const ACROSS: Gaps = { mark: 8, number: 38 };
const UPRIGHT: Gaps = { mark: 5, number: 20 };
const FADER: Gaps = { mark: 5, number: 14 };

const isRound = (step: number) => [1, 2, 5].includes(Number((step / decade(step)).toFixed(6)));
const decade = (value: number) => 10 ** Math.floor(Math.log10(value) + 1e-9);
const clean = (value: number) => Number(value.toFixed(6)) + 0; // no -0

/** Least 1, 2 or 5 × 10ⁿ that is not below `value`. */
function roundUp(value: number): number {
  const power = decade(value);
  return [1, 2, 5, 10].map((n) => n * power).find((step) => step >= value * (1 - 1e-9))!;
}

function linear(min: number, max: number, length: number, gaps: Gaps) {
  const perPx = (max - min) / length;
  const major = roundUp(gaps.number * perPx);
  const parts = [10, 5, 4, 2].find((n) => isRound(major / n) && major / n >= gaps.mark * perPx) ?? 1;
  const step = major / parts;
  const first = Math.ceil(min / step - 1e-9);
  const last = Math.floor(max / step + 1e-9);
  return Array.from({ length: last - first + 1 }, (_, i) => {
    const isMajor = (first + i) % parts === 0;
    return { value: clean((first + i) * step), major: isMajor, numbered: isMajor };
  });
}

function logarithmic(min: number, max: number, length: number, gaps: Gaps) {
  const perDecade = length / Math.log10(max / min);
  // 1, 2, 5, 10 …: their closest marks are a factor 2 apart; 1, 2, 3 … 10: 9 and 10.
  const numbered = perDecade * Math.log10(2) >= gaps.number ? [1, 2, 5] : [1];
  const marks =
    perDecade * Math.log10(10 / 9) >= gaps.mark / 2
      ? [1, 2, 3, 4, 5, 6, 7, 8, 9]
      : perDecade * Math.log10(2) >= gaps.mark
        ? [1, 2, 5]
        : [1];
  const every = Math.ceil(gaps.number / perDecade); // on a very short track, not every decade
  const ticks = [];
  for (let exponent = Math.floor(Math.log10(min) + 1e-9); 10 ** exponent <= max; exponent++) {
    for (const n of marks) {
      const value = clean(n * 10 ** exponent);
      if (value < min || value > max) continue;
      ticks.push({ value, major: n === 1, numbered: numbered.includes(n) && exponent % every === 0 });
    }
  }
  return ticks;
}

/** Graduations of a slider (`Slider.svelte`) whose track is `length` px long. `signed`: with a
 * "+" before the positive numbers. */
export function sliderTicks(
  min: number,
  max: number,
  scale: Scale,
  length: number,
  { vertical = false, signed = false } = {},
): Tick[] {
  if (!(length > 0) || !(max > min) || (scale === "log" && !(min > 0))) return [];
  const gaps = vertical ? UPRIGHT : ACROSS;
  const ticks = (scale === "log" ? logarithmic : linear)(min, max, length, gaps);
  const kilo = max >= 10000; // frequencies; 1000 ms stays 1000
  const text = (v: number) =>
    `${signed && v > 0 ? "+" : ""}${kilo && v >= 1000 ? `${v / 1000}k` : v}`;
  return ticks.map(({ value, major, numbered }) => ({
    value,
    pos: toPos(value, min, max, scale),
    major,
    text: numbered ? text(value) : "",
  }));
}

// The gain fader's scale is not uniform (dbToPos): its marks are chosen by hand.
const FADER_MARKS = [12, 9, 6, 3, 0, -5, -10, -15, -20, -25, -30, -35, -40, -45, -50, -55, -60];
const FADER_NUMBERS = [
  [12, 6, 0, -10, -20, -30, -40, -50, GAIN_MIN],
  [12, 0, -20, -40, GAIN_MIN],
  [0],
];

/** Graduations of the gain fader (`Fader.svelte`). */
export function faderTicks(length: number): Tick[] {
  if (!(length > 0)) return [];
  const fits = (values: number[], gap: number) =>
    values.every((db, i) => i === 0 || (dbToPos(values[i - 1]!) - dbToPos(db)) * length >= gap);
  const numbers = FADER_NUMBERS.find((values) => fits(values, FADER.number))!;
  const marks = fits(FADER_MARKS, FADER.mark) ? FADER_MARKS : numbers;
  return marks.map((db) => ({
    value: db,
    pos: dbToPos(db),
    major: numbers.includes(db),
    text: numbers.includes(db) ? formatDb(db, 0) : "",
  }));
}
