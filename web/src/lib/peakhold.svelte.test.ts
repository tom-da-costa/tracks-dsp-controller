import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PEAK_HOLD_MS, peakHold } from "./peakhold.svelte";

/** Lets the pending effects run (the timers are fake). */
const settle = () => vi.advanceTimersByTimeAsync(0);

describe("peakHold", () => {
  let stop = () => {};
  beforeEach(() => void vi.useFakeTimers());
  afterEach(() => {
    stop();
    vi.useRealTimers();
  });

  function meter() {
    let level = $state<number | null>(null);
    let held!: { readonly db: number | null };
    stop = $effect.root(() => {
      held = peakHold(() => level);
    });
    return {
      set(db: number | null) {
        level = db;
        return settle();
      },
      get db() {
        return held.db;
      },
    };
  }

  it("keeps the highest level, then falls to the current one", async () => {
    const m = meter();
    await m.set(-10);
    await vi.advanceTimersByTimeAsync(200);
    await m.set(-30);
    expect(m.db).toBe(-10);
    await m.set(-5);
    expect(m.db).toBe(-5);
    await m.set(-40);
    await vi.advanceTimersByTimeAsync(PEAK_HOLD_MS - 1);
    expect(m.db).toBe(-5);
    await vi.advanceTimersByTimeAsync(1); // even if the level does not move any more
    expect(m.db).toBe(-40);
  });

  it("holds nothing without a live level", async () => {
    const m = meter();
    await m.set(-10);
    await m.set(null);
    expect(m.db).toBeNull();
    await m.set(-50);
    expect(m.db).toBe(-50);
  });
});
