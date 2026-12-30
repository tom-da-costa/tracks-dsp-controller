// Settings shown as strips, one per channel, like the mixer (Params tab): the numeric fields
// become columns with a vertical slider (Field.svelte) and the sections drop their card
// (Section.svelte). Set for a whole subtree through a context.

import { getContext, setContext } from "svelte";

const STRIP = Symbol("strip-layout");
const UPRIGHT = Symbol("upright-fields");
const DESK = Symbol("desk-layout");

export function setStripLayout(on = true): void {
  setContext(STRIP, on);
}

export function inStrip(): boolean {
  return getContext<boolean | undefined>(STRIP) ?? false;
}

/** Vertical fields in an ordinary card (compressor and limiter of the channel page). */
export function setUprightFields(): void {
  setContext(UPRIGHT, true);
}

/** Fields are columns with a vertical slider: in a strip, or where asked for. */
export function uprightFields(): boolean {
  return inStrip() || (getContext<boolean | undefined>(UPRIGHT) ?? false);
}

/** The channel page fitted to a large screen (ChannelDesk): cards do not fold, and the graphs and
 * sliders take the height that their card has instead of a fixed one. */
export function setDeskLayout(): void {
  setContext(DESK, true);
}

export function inDesk(): boolean {
  return getContext<boolean | undefined>(DESK) ?? false;
}
