// The small graphs of the Live strips: the level history and the frequency response. Both are shown
// by default, set in the panel of Live's channel picker and remembered in this browser.

export class LiveOption {
  shown = $state(true);

  constructor(private readonly storageKey: string) {
    try {
      this.shown = localStorage.getItem(storageKey) !== "0";
    } catch {
      // not available: shown
    }
  }

  set(shown: boolean): void {
    this.shown = shown;
    try {
      localStorage.setItem(this.storageKey, shown ? "1" : "0");
    } catch {
      // not persisted: fine
    }
  }
}

export const liveHistory = new LiveOption("dsp408.live.history");
export const liveResponse = new LiveOption("dsp408.live.response");
