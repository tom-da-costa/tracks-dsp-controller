// Whether the Live strips show the level history under the channel's name: on by default, set in
// the panel of Live's channel picker and remembered in this browser.

const STORAGE_KEY = "dsp408.live.history";

export class LiveHistoryChoice {
  shown = $state(true);

  constructor() {
    try {
      this.shown = localStorage.getItem(STORAGE_KEY) !== "0";
    } catch {
      // not available: shown
    }
  }

  set(shown: boolean): void {
    this.shown = shown;
    try {
      localStorage.setItem(STORAGE_KEY, shown ? "1" : "0");
    } catch {
      // not persisted: fine
    }
  }
}

export const liveHistory = new LiveHistoryChoice();
