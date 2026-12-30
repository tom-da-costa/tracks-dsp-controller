// What the two drawings of the level history share (LevelHistory on the channel page, MiniHistory
// in the Live strips and the All-in-one columns): the meters of a channel, and the colours of the meters.

import { app } from "./app.svelte";
import type { HistoryChannels } from "./history";
import { links } from "./links.svelte";
import { METER_COLORS, METER_ZONES, meterPos } from "./scale";

/** The meters of `path`, merged over its link group with "Merge linked channels". */
export function historyChannels(path: string): HistoryChannels {
  const isOutput = path.startsWith("outputs.");
  const indexes = links.members(path).map((p) => Number(p.split(".")[1]));
  const offset = isOutput ? (app.hello?.profile.input_count ?? 4) : 0;
  return { meters: indexes.map((i) => i + offset), outputs: isOutput ? indexes : [] };
}

/** Hard colour stops at the meter's zones, from the top of the plot (0) down (1). */
export function zoneStops(min: number, max: number): (readonly [number, string])[] {
  const at = (db: number) => 1 - meterPos(db, min, max);
  const { yellow, orange, red } = METER_ZONES;
  return [
    [0, METER_COLORS.red],
    [at(red), METER_COLORS.red],
    [at(red), METER_COLORS.orange],
    [at(orange), METER_COLORS.orange],
    [at(orange), METER_COLORS.yellow],
    [at(yellow), METER_COLORS.yellow],
    [at(yellow), METER_COLORS.green],
    [1, METER_COLORS.green],
  ];
}
