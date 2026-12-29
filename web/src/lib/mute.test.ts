import { describe, expect, it } from "vitest";
import { muteReach, waitingDsps } from "./mute";
import type { MuteAllMessage } from "./types";

type Status = NonNullable<MuteAllMessage["dsps"]>[number]["status"];

function message(...statuses: Status[]): MuteAllMessage {
  return {
    active: true,
    by: "FOH",
    at: 0,
    dsps: statuses.map((status, i) => ({ id: `dsp${i}`, status })),
  };
}

describe("mute all", () => {
  it("says that all is muted only when it is", () => {
    expect(muteReach(message("muted"), 1)).toBe("all");
    expect(muteReach(message("muted", "muted"), 2)).toBe("all");
    expect(muteReach(message("partly"), 1)).toBe("partly");
    expect(muteReach(message("muted", "partly"), 2)).toBe("partly");
    expect(muteReach(message("muted", "waiting"), 2)).toBe("partly");
    expect(muteReach(message("muted"), 2)).toBe("partly"); // the other one has its inputs back
  });

  it("does not claim anything before a DSP confirmed", () => {
    expect(muteReach(message("muting"), 1)).toBe("asked");
    expect(muteReach(message("waiting", "muting"), 2)).toBe("asked");
  });

  it("shows nothing without one", () => {
    expect(muteReach(null, 1)).toBeNull();
    expect(muteReach({ active: false }, 1)).toBeNull();
  });

  it("names the DSPs it could not reach", () => {
    expect(waitingDsps(message("muted", "waiting", "muting"))).toEqual(["dsp1"]);
    expect(waitingDsps(null)).toEqual([]);
  });
});
