// Preset files (.prs) of the official t.racks editor: a 16-byte header ("***DSP408V010***"),
// the preset name (14 bytes) and the config. The server checks everything; this only reads
// what the import dialog shows (docs/PROTOCOL.md §7.1).

import { t } from "./i18n/index.svelte";
import { nativeApp } from "./native";

export const PRESET_FILE_MAX_BYTES = 16 * 1024;
export const BACKUP_MAX_BYTES = 256 * 1024; // backup of the stored presets, a .zip

/** "U05" for slot 5; "F00", the factory preset, for 0. */
export function slotLabel(slot: number): string {
  return slot === 0 ? "F00" : `U${String(slot).padStart(2, "0")}`;
}

export interface PresetFileInfo {
  model: string; // "408", "206", "204"
  name: string;
}

/** Model and preset name of a preset file, or an error message. */
export function readPresetFile(bytes: Uint8Array): PresetFileInfo | string {
  if (bytes.length > PRESET_FILE_MAX_BYTES) return t("presets.file_too_large");
  const header = latin1(bytes.subarray(0, 16));
  const match = /^\*\*\*DSP(\d{3})\S*\s*\*\*\*$/.exec(header);
  if (bytes.length < 30 || !match) return t("presets.file_not_prs");
  return {
    model: match[1] ?? "",
    name: latin1(bytes.subarray(16, 30)).replace(/\0.*$/s, "").trimEnd(),
  };
}

/** A preset name the DSP accepts: printable ASCII, accents dropped ("é" → "e"), 14 at most. */
export function asciiName(name: string, length = 14): string {
  const plain = [...name.normalize("NFC")]
    .map((c) => c.normalize("NFKD").replace(/[^\x20-\x7e]/g, "") || "?")
    .join("");
  return plain.slice(0, length).trimEnd();
}

export function toBase64(bytes: Uint8Array): string {
  let text = "";
  for (const b of bytes) text += String.fromCharCode(b);
  return btoa(text);
}

export function fromBase64(data: string): Uint8Array<ArrayBuffer> {
  return Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
}

/** Let the browser save ``bytes`` as ``filename``. */
export function download(bytes: Uint8Array<ArrayBuffer>, filename: string): void {
  const app = nativeApp();
  if (app) {
    // The WebView ignores <a download> of a blob: URL.
    app.saveFile(toBase64(bytes), filename, "application/octet-stream");
    return;
  }
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function latin1(bytes: Uint8Array): string {
  return String.fromCharCode(...bytes);
}
