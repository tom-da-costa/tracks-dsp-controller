// The Android app (android/) embeds this UI in a WebView and exposes a small bridge as
// `window.TdspAndroid`, present before the page's scripts run. The same build serves both: in a
// browser the bridge is absent and nothing changes.
//
// In the app: the page's origin is not a server (the login asks which one), the app is already
// full screen, its version is the frontend's, and files are saved through Android's file picker
// (a WebView ignores <a download> of a blob: URL).

export interface NativeBridge {
  appVersion(): string;
  saveFile(base64: string, filename: string, mimeType: string): void;
  /** Direct mode (direct.ts): start the server embedded in the app, without waiting for it. */
  startServer?(): void;
  /** JSON of the embedded server: {"state": "starting" | "running" | "failed" | "stopped"},
   * with `origin` and `pin` when it runs, `error` when it failed. */
  serverState?(): string;
  stopServer?(): void;
}

export function nativeApp(): NativeBridge | null {
  const bridge = (globalThis as { TdspAndroid?: NativeBridge }).TdspAndroid;
  return bridge && typeof bridge.appVersion === "function" ? bridge : null;
}
