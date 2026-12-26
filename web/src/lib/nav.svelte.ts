// Navigation: main tab plus the sub-tab of "Params" (a setting), "…" (a tool) and "Channels" (a
// channel), mirrored in the URL hash (#params/gain, #more/loud, #channels/outputs.3, #aio …) so
// that reloads and the browser's back button (or a phone's back gesture) work. The screen lock
// freezes it. #link, #matrix, #loud and #limiter, from when those were tabs of their own, lead to
// their sub-tabs.

import { app } from "./app.svelte";
import type { TextKey } from "./i18n/index.svelte";

/** The tabs: key, label (i18n key), icon. */
export const TABS = [
  ["live", "tab.live", "🎛"],
  ["params", "tab.params", "🎚"],
  ["channels", "tab.channels", "🔈"],
  ["aio", "tab.aio", "▥"],
  ["presets", "tab.presets", "☰"],
  ["settings", "tab.settings", "⚙"],
  ["help", "tab.help", "❓"],
  ["more", "tab.more", "⋯"],
] as const satisfies readonly (readonly [string, TextKey, string])[];
export type Tab = (typeof TABS)[number][0];

/** The settings: the sub-tabs of "Params", in the rail, in this order, and the blocks of the
 * all-in-one view. Key, label (i18n key). */
export const PARAMS = [
  ["link", "param.link"],
  ["matrix", "param.matrix"],
  ["gain", "param.gain"],
  ["delay", "param.delay"],
  ["eq", "param.eq"],
  ["filters", "param.filters"],
  ["comp", "param.comp"],
  ["limit", "param.limit"],
  ["gate", "param.gate"],
  ["geq", "param.geq"],
] as const satisfies readonly (readonly [string, TextKey])[];
export type Param = (typeof PARAMS)[number][0];

/** The sub-tabs of "…": key, label (i18n key). */
export const TOOLS = [
  ["loud", "tab.loud"],
  ["limiter", "tab.limiter"],
] as const satisfies readonly (readonly [string, TextKey])[];
export type Tool = (typeof TOOLS)[number][0];

/** Which channels a setting exists on. */
export const PARAM_SCOPE: Record<Param, "all" | "inputs" | "outputs"> = {
  gain: "all",
  delay: "all",
  eq: "all",
  filters: "all",
  comp: "outputs",
  limit: "outputs",
  gate: "inputs",
  geq: "inputs",
  matrix: "outputs",
  link: "all",
};

const CHANNEL = /^(inputs|outputs)\.(\d+)$/;

export function isChannelPath(text: string): boolean {
  return CHANNEL.test(text);
}

/** Label of a channel slot: "In A" for inputs.0, "Out 3" for outputs.2. */
export function slotLabel(path: string): string {
  const match = CHANNEL.exec(path);
  if (!match) return path;
  const n = Number(match[2]);
  return match[1] === "inputs" ? `In ${String.fromCharCode(65 + n)}` : `Out ${n + 1}`;
}

function isParam(text: string): text is Param {
  return PARAMS.some(([key]) => key === text);
}

function isTool(text: string): text is Tool {
  return TOOLS.some(([key]) => key === text);
}

function isTab(text: string): text is Tab {
  return TABS.some(([key]) => key === text);
}

class Nav {
  tab = $state<Tab>("live");
  param = $state<Param>("gain");
  tool = $state<Tool>("loud");
  channel = $state("inputs.0");
  /** Open/closed state of collapsible sections, by section id. */
  sections = $state<Record<string, boolean>>({});

  constructor() {
    this.fromHash();
  }

  get hash(): string {
    if (this.tab === "params") return `params/${this.param}`;
    if (this.tab === "more") return `more/${this.tool}`;
    if (this.tab === "channels") return `channels/${this.channel}`;
    return this.tab;
  }

  /** Locked screen: the view stays as it is (tabs, sub-tabs, channel shown). */
  private get frozen(): boolean {
    return app.screenLocked;
  }

  fromHash(): void {
    if (this.frozen) {
      this.go(false); // back / forward while locked: put the current view's URL back
      return;
    }
    const [head = "", sub = ""] = location.hash.slice(1).split("/");
    if (head === "link" || head === "matrix") {
      this.tab = "params"; // their address when they were tabs of their own
      this.param = head;
      this.go(false);
    } else if (isTool(head)) {
      this.tab = "more"; // likewise
      this.tool = head;
      this.go(false);
    } else if (isTab(head)) {
      this.tab = head;
      if (head === "params" && isParam(sub)) this.param = sub;
      if (head === "more" && isTool(sub)) this.tool = sub;
      if (head === "channels" && isChannelPath(sub)) this.channel = sub;
    } else if (isChannelPath(head)) {
      this.tab = "channels"; // links of the previous UI (#outputs.3)
      this.channel = head;
      this.go(false);
    } else if (head === "mixer") {
      this.tab = "params"; // link of the previous UI
      this.param = "gain";
      this.go(false);
    }
  }

  private go(push: boolean): void {
    const url = `#${this.hash}`;
    if (url === location.hash) return;
    if (push) history.pushState({ nav: true }, "", url);
    else history.replaceState(history.state, "", url);
  }

  select(tab: Tab): void {
    if (this.frozen) return;
    this.tab = tab;
    this.go(false);
  }

  selectParam(param: Param): void {
    if (this.frozen) return;
    this.tab = "params";
    this.param = param;
    this.go(false);
  }

  selectTool(tool: Tool): void {
    if (this.frozen) return;
    this.tab = "more";
    this.tool = tool;
    this.go(false);
  }

  selectChannel(path: string): void {
    if (this.frozen) return;
    this.tab = "channels";
    this.channel = path;
    this.go(false);
  }

  /** Jump to a channel from another view; "back" returns to that view. */
  open(path: string): void {
    if (this.frozen) return;
    this.tab = "channels";
    this.channel = path;
    this.go(true);
  }

  isOpen(id: string, fallback = true): boolean {
    return this.sections[id] ?? fallback;
  }

  toggle(id: string, fallback = true): void {
    this.sections[id] = !this.isOpen(id, fallback);
  }
}

export const nav = new Nav();
