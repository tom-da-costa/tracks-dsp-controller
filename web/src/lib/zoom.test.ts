import { describe, expect, it } from "vitest";
import { layoutScale, measuresScreenPx, pointIn } from "./zoom";

describe("zoom", () => {
  it("is only used where zoomed elements are measured in screen px", () => {
    expect(measuresScreenPx(50)).toBe(true);
    expect(measuresScreenPx(100)).toBe(false); // layout px, or no CSS zoom at all
  });

  it("converts screen px to layout px", () => {
    expect(layoutScale({ width: 400 }, 500)).toBe(1.25);
    expect(layoutScale({ width: 500 }, 500)).toBe(1);
    expect(layoutScale({ width: 0 }, 0)).toBe(1); // not laid out yet
  });

  it("gives the pointer's position in the element", () => {
    const rect = { left: 100, top: 40, width: 400 };
    expect(pointIn({ clientX: 300, clientY: 80 }, rect, 500)).toEqual({ x: 250, y: 50 });
    expect(pointIn({ clientX: 300, clientY: 80 }, rect, 400)).toEqual({ x: 200, y: 40 });
  });
});
