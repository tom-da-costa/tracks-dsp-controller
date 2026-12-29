import { afterEach, describe, expect, it, vi } from "vitest";

// 2 inputs, 3 outputs with Out 1 + Out 3 linked; nav reads the URL hash at import.
const fake = vi.hoisted(() => {
  globalThis.location = { hash: "" } as Location;
  const channel = (linked: number[] = []) => ({ linked });
  return {
    app: {
      screenLocked: false,
      hello: { profile: { input_count: 2 } },
      device: {
        inputs: [channel(), channel()],
        outputs: [channel([2]), channel(), channel([0])],
      },
    },
  };
});
vi.mock("./app.svelte", () => ({ app: fake.app }));

const { links } = await import("./links.svelte");
const { historyChannels, zoneStops } = await import("./levelplot");
const { METER_COLORS } = await import("./scale");

afterEach(() => {
  links.merge = false;
});

describe("level history of a channel", () => {
  it("reads the outputs' meters after the inputs', merged over a link group", () => {
    expect(historyChannels("inputs.1")).toEqual({ meters: [1], outputs: [] });
    expect(historyChannels("outputs.0")).toEqual({ meters: [2], outputs: [0] });
    links.merge = true;
    expect(historyChannels("outputs.0")).toEqual({ meters: [2, 4], outputs: [0, 2] });
  });

  it("changes colour at the meter's zones, from the top down", () => {
    const stops = zoneStops(-40, 20);
    const offsets = stops.map(([offset]) => offset);
    expect(offsets).toEqual([...offsets].sort((a, b) => a - b));
    expect(stops[0]).toEqual([0, METER_COLORS.red]);
    expect(stops.at(-1)).toEqual([1, METER_COLORS.green]);
  });
});
