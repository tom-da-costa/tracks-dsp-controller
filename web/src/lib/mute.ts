// Mute all (issue #72): the server mutes every input of every DSP (server/mute.py). What the
// banner says of it.
import type { MuteAllMessage } from "./types";

/** How long the button must be held: not hit by accident, still fast. */
export const MUTE_HOLD_MS = 500;

/** How far it went: "all" (every input of every DSP is muted), "partly" (some are back on),
 * "asked" (no DSP confirmed it yet); null when there is none to undo. */
export type MuteReach = "all" | "partly" | "asked" | null;

export function muteReach(message: MuteAllMessage | null, dspCount: number): MuteReach {
  const statuses = message?.active ? (message.dsps ?? []).map((dsp) => dsp.status) : [];
  if (statuses.length === 0) return null;
  const reached = statuses.filter((status) => status === "muted" || status === "partly");
  if (reached.length === 0) return "asked";
  // A DSP that is not listed any more has its inputs back.
  const all = statuses.length === dspCount && statuses.every((status) => status === "muted");
  return all ? "all" : "partly";
}

/** The DSPs that will be muted once they are back online. */
export function waitingDsps(message: MuteAllMessage | null): string[] {
  return (message?.dsps ?? []).filter((dsp) => dsp.status === "waiting").map((dsp) => dsp.id);
}
