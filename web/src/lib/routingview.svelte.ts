// What Params › Routing shows: the matrix, the cables, or both (default). They set the same
// routing (Matrix.svelte), so this is a matter of taste, remembered in this browser.

const STORAGE_KEY = "dsp408.routingView";

export const ROUTING_VIEWS = ["both", "grid", "cables"] as const;
export type RoutingView = (typeof ROUTING_VIEWS)[number];

function isView(value: unknown): value is RoutingView {
  return ROUTING_VIEWS.some((view) => view === value);
}

export class RoutingViewChoice {
  view = $state<RoutingView>("both");

  constructor() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (isView(saved)) this.view = saved;
    } catch {
      // not available: both
    }
  }

  get grid(): boolean {
    return this.view !== "cables";
  }

  get cables(): boolean {
    return this.view !== "grid";
  }

  set(view: string): void {
    if (!isView(view)) return;
    this.view = view;
    try {
      localStorage.setItem(STORAGE_KEY, view);
    } catch {
      // not persisted: fine
    }
  }
}

export const routingView = new RoutingViewChoice();
