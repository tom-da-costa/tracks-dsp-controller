import { describe, expect, it } from "vitest";
import { DESK_HEIGHT, DESK_WIDTH, deskLayout } from "./desk";

describe("channel page on a large screen", () => {
  it("scrolls where it would be too small to read", () => {
    expect(deskLayout(280, 716)).toBeNull(); // phone
    expect(deskLayout(754, 1100)).toBeNull(); // 11-inch tablet, portrait
    expect(deskLayout(1600, 500)).toBeNull(); // wide but short window
  });

  it("keeps the full size when there is room", () => {
    // 1920 x 945 at 80 %
    expect(deskLayout(2320, 1157)).toEqual({ scale: 1, width: 2320, height: 1157 });
  });

  it("is reduced to fill the room exactly on smaller screens", () => {
    const rooms = [
      [1720, 951], // 1440 x 780 at 80 %
      [1286, 976], // 13-inch tablet
      [1100, 716], // 11-inch tablet, with the browser's bars
    ] as const;
    for (const [width, height] of rooms) {
      const page = deskLayout(width, height)!;
      expect(page.scale).toBeLessThan(1);
      expect(page.width * page.scale).toBeCloseTo(width);
      expect(page.height * page.scale).toBeCloseTo(height);
      expect(page.width).toBeGreaterThanOrEqual(DESK_WIDTH - 0.01);
      expect(page.height).toBeGreaterThanOrEqual(DESK_HEIGHT - 0.01);
    }
  });
});
