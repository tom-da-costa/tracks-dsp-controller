import { describe, expect, it } from "vitest";
import { boxAt, cable, inputPort, layout, outputPort } from "./patchbay";

describe("patch bay", () => {
  const bay = layout(4, 8, 600, 50, 10);

  it("stacks the outputs and spreads the inputs over the same height", () => {
    expect(bay.height).toBe(8 * 50 + 7 * 10);
    expect(bay.outputs.map((b) => b.y)).toEqual([0, 60, 120, 180, 240, 300, 360, 420]);
    expect(bay.inputs.map((b) => b.y)).toEqual([30, 150, 270, 390]);
    expect(bay.outputs[0]!.x + bay.outputs[0]!.w).toBe(600);
  });

  it("leaves room for the cables on a phone, and suits the DSP 204 and 206", () => {
    const phone = layout(4, 8, 280, 50, 10);
    expect(phone.outputs[0]!.x - phone.inputs[0]!.w).toBeGreaterThanOrEqual(80);
    for (const outputs of [4, 6]) {
      const { inputs, height } = layout(2, outputs, 600, 50, 10);
      expect(inputs[0]!.y).toBeGreaterThanOrEqual(0);
      expect(inputs[1]!.y + 50).toBeLessThanOrEqual(height);
    }
  });

  it("draws a cable between two ports", () => {
    expect(cable({ x: 0, y: 10 }, { x: 100, y: 50 })).toBe("M0.0,10.0C50.0,10.0 50.0,50.0 100.0,50.0");
    expect(inputPort(bay.inputs[0]!)).toEqual({ x: 204, y: 55 });
    expect(outputPort(bay.outputs[1]!)).toEqual({ x: 396, y: 85 });
  });

  it("drops on the box under the pointer, or on the nearest one within reach", () => {
    expect(boxAt({ x: 500, y: 85 }, bay.outputs, 24)).toBe(1);
    expect(boxAt({ x: 380, y: 85 }, bay.outputs, 24)).toBe(1);
    expect(boxAt({ x: 500, y: 57 }, bay.outputs, 24)).toBe(1); // in the gap, closer to the second
    expect(boxAt({ x: 300, y: 85 }, bay.outputs, 24)).toBeNull();
    expect(boxAt({ x: 500, y: 85 }, bay.outputs, 0)).toBe(1);
  });
});
