// What the Peaks tab shows: one of the two periods (remembered in this browser), and the channel
// whose details are unfolded.

const STORAGE_KEY = "dsp408.peaks.period";

/** "recent": the sliding period; "reset": since the last reset. */
export type Period = "recent" | "reset";

function load(): Period {
  try {
    return localStorage.getItem(STORAGE_KEY) === "reset" ? "reset" : "recent";
  } catch {
    return "recent";
  }
}

class PeaksView {
  period = $state<Period>(load());
  open = $state<string | null>(null);

  setPeriod(period: Period): void {
    this.period = period;
    try {
      localStorage.setItem(STORAGE_KEY, period);
    } catch {
      // not persisted: fine
    }
  }

  toggle(path: string): void {
    this.open = this.open === path ? null : path;
  }
}

export const peaksView = new PeaksView();
