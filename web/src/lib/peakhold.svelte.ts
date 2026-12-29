// Peak hold of the meters: a line at the highest level of the last few seconds, as on a hardware
// console. (The highest level since the last reset is counted by the server: lib/counters.ts.)

export const PEAK_HOLD_MS = 3000;

/**
 * The held level of one meter (null = no live level: no stale peak either). Call it while a
 * component initialises: it sets up an effect.
 */
export function peakHold(level: () => number | null): { readonly db: number | null } {
  let shown = $state<number | null>(null);
  // Not reactive: the effect writes them, and must only follow the level.
  let peak: number | null = null;
  let at = 0;

  function hold(db: number | null) {
    shown = peak = db;
    at = performance.now();
  }

  $effect(() => {
    const db = level();
    const left = at + PEAK_HOLD_MS - performance.now();
    if (db === null || peak === null || db >= peak || left <= 0) {
      hold(db);
      return;
    }
    // A level that stays the same does not run this again: the peak must still fall.
    const timer = setTimeout(() => hold(db), left);
    return () => clearTimeout(timer);
  });
  return {
    get db() {
      return shown;
    },
  };
}
