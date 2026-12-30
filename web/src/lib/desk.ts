// The channel page on a large screen (ChannelDesk.svelte): everything fits, the page does not
// scroll. Which layout a given room allows, and which settings each tab under the graph shows.

import type { BlockKey } from "./chain";

/** Room for the page, in layout px (lib/zoom.ts), its row of channels included. */
export interface DeskLayout {
  /** The EQ's bands and the other settings are all shown at once; else one tab at a time. */
  all: boolean;
  /** The level history and the counters have a column of their own, at the right. */
  side: boolean;
}

/** Null: not enough room, the page is a scrolling column (ChannelDetail.svelte). */
export function deskLayout(width: number, height: number): DeskLayout | null {
  if (width < 900 || height < 650) return null;
  return { all: width >= 1700 && height >= 1040, side: width >= 2100 };
}

/** The tabs: `set` is the filters, the dynamics, the delay and the routing side by side. */
export type Pane = "set" | "eq" | "misc" | "dyn" | "geq" | "levels";

export function deskPanes(isOutput: boolean, { all, side }: DeskLayout): Pane[] {
  return [
    ...(all ? (["set"] as const) : (["eq", "misc", "dyn"] as const)),
    ...(isOutput ? [] : (["geq"] as const)),
    ...(side ? [] : (["levels"] as const)),
  ];
}

/** The tab shown: the one picked, or its nearest on this channel and in this layout. */
export function shownPane(picked: Pane, panes: readonly Pane[]): Pane {
  return panes.includes(picked) ? picked : panes[0]!;
}

const PANES: Partial<Record<BlockKey, Pane>> = {
  matrix: "misc",
  filters: "misc",
  delay: "misc",
  eq: "eq",
  geq: "geq",
  gate: "dyn",
  comp: "dyn",
  limit: "dyn",
};

/** The tab with the settings of a block of the signal path; null: always shown (channel strip). */
export function paneOf(block: BlockKey): Pane | null {
  return PANES[block] ?? null;
}
