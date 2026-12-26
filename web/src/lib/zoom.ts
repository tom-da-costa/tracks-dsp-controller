// The interface is shown at 80 % on a computer (app.css, `zoom` on the root element); touch
// screens keep the full size, for the fingers.
//
// Under a CSS zoom, pointer events and getBoundingClientRect() are in screen px, while
// clientWidth, SVG coordinates and scrollLeft are in layout px: convert with the helpers below.

/**
 * Lets app.css reduce the interface, if this browser measures zoomed elements in screen px.
 * Older ones (Chrome before 128, for example) return layout px, which no longer match the
 * pointer: a fader would not follow the mouse. Those keep the full size.
 */
export function enableZoom(root: HTMLElement): void {
  const probe = document.createElement("div");
  probe.style.cssText = "position:absolute;visibility:hidden;width:100px;height:1px;zoom:0.5";
  root.appendChild(probe);
  const width = probe.getBoundingClientRect().width;
  probe.remove();
  root.classList.toggle("zoomable", measuresScreenPx(width));
}

/** `width`: measured width of a 100 px element at zoom 0.5. */
export function measuresScreenPx(width: number): boolean {
  return Math.abs(width - 50) < 1;
}

/** Layout px per screen px, for an element `layoutWidth` px wide. */
export function layoutScale(rect: { width: number }, layoutWidth: number): number {
  return rect.width > 0 && layoutWidth > 0 ? layoutWidth / rect.width : 1;
}

/** Position of a pointer event in an element, in the element's layout px. */
export function pointIn(
  event: { clientX: number; clientY: number },
  rect: { left: number; top: number; width: number },
  layoutWidth: number,
): { x: number; y: number } {
  const scale = layoutScale(rect, layoutWidth);
  return { x: (event.clientX - rect.left) * scale, y: (event.clientY - rect.top) * scale };
}
