// The channel page on a computer or a large tablet (ChannelDesk.svelte): every setting of the
// channel is on the screen at once, without scrolling or tabs. Where there is not enough room for
// that, the whole page is reduced until it fits.

/** The room the page needs at full size, in layout px (lib/zoom.ts), row of channels included. The
 * same for inputs and outputs: the size does not change from one channel to the next. */
export const DESK_WIDTH = 1520;
export const DESK_HEIGHT = 980;
/** Smaller than this, the texts are not readable any more. */
export const MIN_SCALE = 0.62;

export interface DeskLayout {
  scale: number;
  /** The size of the page before it is reduced: once reduced, it fills the room exactly. */
  width: number;
  height: number;
}

/** Null: not enough room (phone, small window), the page scrolls (ChannelDetail.svelte). */
export function deskLayout(width: number, height: number): DeskLayout | null {
  const scale = Math.min(1, width / DESK_WIDTH, height / DESK_HEIGHT);
  return scale < MIN_SCALE ? null : { scale, width: width / scale, height: height / scale };
}
