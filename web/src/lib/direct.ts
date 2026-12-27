// Direct mode of the Android app (prototype): the app runs its own copy of the server, on the
// phone's loopback interface, and the UI logs in to it by itself. That server keeps nothing: the
// DSPs added in this mode are remembered here and added again each time it starts.
//
// Nothing here applies in a browser, nor in an app without an embedded server.

import { leaveEmbedded, useEmbedded } from "./backend";
import { nativeApp } from "./native";

const WANTED_KEY = "dsp408.direct";
const DSPS_KEY = "dsp408.direct_dsps";
const POLL_MS = 100;
const START_TIMEOUT_MS = 40_000;

/** A DSP to add again. Its lock code is not kept: the UI asks for it. */
export interface SavedDsp {
  address: string;
  name: string;
  model: string;
}

interface ServerState {
  state: "starting" | "running" | "failed" | "stopped";
  origin?: string;
  pin?: string;
  error?: string;
}

let running = false;
let restore = false;

export function available(): boolean {
  return typeof nativeApp()?.startServer === "function";
}

/** Whether the app was last used in this mode: it then starts in it. */
export function wanted(): boolean {
  return available() && localStorage.getItem(WANTED_KEY) === "1";
}

/** Start the app's server (or find it running) and make it the backend of this page. */
export async function start(): Promise<{ origin: string; pin: string }> {
  const app = nativeApp();
  if (!app?.startServer || !app.serverState) throw new Error("not available");
  app.startServer();
  const deadline = Date.now() + START_TIMEOUT_MS;
  for (;;) {
    const server = JSON.parse(app.serverState()) as ServerState;
    if (server.state === "running" && server.origin && server.pin) {
      useEmbedded(server.origin);
      localStorage.setItem(WANTED_KEY, "1");
      running = restore = true;
      return { origin: server.origin, pin: server.pin };
    }
    if (server.state === "failed") throw new Error(server.error ?? "failed");
    if (Date.now() > deadline) throw new Error("timeout");
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
}

/** Stop the app's server and go back to choosing one. */
export function leave(): void {
  if (!available()) return;
  running = restore = false;
  localStorage.removeItem(WANTED_KEY);
  nativeApp()?.stopServer?.();
  leaveEmbedded();
}

/** True once after a start: the server, if it has no DSP, needs the saved ones. */
export function restorePending(): boolean {
  const pending = restore;
  restore = false;
  return pending;
}

export function savedDsps(): SavedDsp[] {
  try {
    const value = JSON.parse(localStorage.getItem(DSPS_KEY) ?? "[]") as unknown;
    return Array.isArray(value) ? (value as SavedDsp[]) : [];
  } catch {
    return [];
  }
}

export function remember(dsp: SavedDsp): void {
  if (!running) return;
  const others = savedDsps().filter((d) => d.name !== dsp.name);
  localStorage.setItem(DSPS_KEY, JSON.stringify([...others, dsp]));
}

export function forget(name: string): void {
  if (!running) return;
  localStorage.setItem(DSPS_KEY, JSON.stringify(savedDsps().filter((d) => d.name !== name)));
}
