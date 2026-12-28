import { afterEach, describe, expect, it, vi } from "vitest";
import { signalLit } from "./signal.svelte";

/** Lets the pending effects run. */
const settle = () => new Promise((resolve) => setTimeout(resolve));

describe("signalLit", () => {
  afterEach(() => void vi.restoreAllMocks());

  it("runs its effect once per meter frame, even if the clock moves meanwhile", async () => {
    let clock = 1000;
    vi.spyOn(performance, "now").mockImplementation(() => clock++);
    let level = $state(-20);
    let reads = 0;
    const stop = $effect.root(() => {
      signalLit(() => {
        reads++;
        return level;
      });
    });
    await settle();
    expect(reads).toBe(1);
    level = -21;
    await settle();
    expect(reads).toBe(2);
    stop();
  });
});
