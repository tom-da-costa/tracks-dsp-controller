// Geometry of the routing patch bay (Matrix.svelte): inputs in a column on the left, outputs on the right, a cable for
// each routing. Positions are computed (not measured), so the cables always meet the boxes.

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface PatchBay {
  height: number;
  inputs: Box[];
  outputs: Box[];
}

/** Boxes for a view `width` px wide: the longer side is stacked with `gap` between its boxes, the
 * other one is spread over the same height. */
export function layout(
  inputCount: number,
  outputCount: number,
  width: number,
  boxHeight: number,
  gap: number,
): PatchBay {
  const rows = Math.max(inputCount, outputCount, 1);
  const height = rows * boxHeight + (rows - 1) * gap;
  const w = Math.min(220, Math.round(width * 0.34));
  const column = (count: number, x: number): Box[] =>
    Array.from({ length: count }, (_, i) => ({
      x,
      y: ((i + 0.5) * (height + gap)) / count - gap / 2 - boxHeight / 2,
      w,
      h: boxHeight,
    }));
  return { height, inputs: column(inputCount, 0), outputs: column(outputCount, width - w) };
}

export interface Point {
  x: number;
  y: number;
}

/** Where cables plug in: the right edge of an input, the left edge of an output. */
export const inputPort = (b: Box): Point => ({ x: b.x + b.w, y: b.y + b.h / 2 });
export const outputPort = (b: Box): Point => ({ x: b.x, y: b.y + b.h / 2 });

/** An S-shaped cable from an input's port to an output's (or to the pointer). */
export function cable(from: Point, to: Point): string {
  const mid = (from.x + to.x) / 2;
  const n = (v: number) => v.toFixed(1);
  return `M${n(from.x)},${n(from.y)}C${n(mid)},${n(from.y)} ${n(mid)},${n(to.y)} ${n(to.x)},${n(to.y)}`;
}

/** Index of the box under `p`, or of the nearest one at most `reach` px away; null if none. */
export function boxAt(p: Point, boxes: readonly Box[], reach: number): number | null {
  let best: number | null = null;
  let bestDistance = reach;
  boxes.forEach((b, i) => {
    const dx = Math.max(b.x - p.x, 0, p.x - (b.x + b.w));
    const dy = Math.max(b.y - p.y, 0, p.y - (b.y + b.h));
    const distance = Math.hypot(dx, dy);
    if (distance < bestDistance || (distance === 0 && best === null)) {
      best = i;
      bestDistance = distance;
    }
  });
  return best;
}
