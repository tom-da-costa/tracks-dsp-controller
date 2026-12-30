// Mirrors src/tracks_dsp_controller/state/models.py and the WebSocket messages of docs/ARCHITECTURE.md §7.

export interface PeqBand {
  gain_db: number;
  freq_hz: number;
  q: number;
  type: number;
  bypass: boolean;
}

export interface Filter {
  freq_hz: number;
  slope: number;
  enabled: boolean;
}

export interface Crossover {
  hpf: Filter;
  lpf: Filter;
}

export interface Gate {
  attack_ms: number;
  release_ms: number;
  hold_ms: number;
  threshold_db: number;
}

export interface Compressor {
  ratio: number;
  attack_ms: number;
  release_ms: number;
  knee_db: number;
  threshold_db: number;
}

export interface Limiter {
  attack_ms: number;
  release_ms: number;
  threshold_db: number;
}

export interface Channel {
  index: number;
  name: string;
  gain_db: number;
  mute: boolean;
  phase: boolean;
  peq: PeqBand[];
  peq_bypass: boolean;
  crossover: Crossover;
  delay_ms: number;
  /** Other members of the link group (indices among inputs or outputs). */
  linked: number[];
}

export interface InputChannel extends Channel {
  geq: number[];
  gate: Gate;
}

export interface OutputChannel extends Channel {
  matrix: boolean[];
  crosspoints_db: number[];
  compressor: Compressor;
  limiter: Limiter;
}

export interface Preset {
  slot: number;
  name: string;
}

export interface DeviceState {
  info: { identity: string; model: string; firmware: string };
  presets: Preset[];
  active_slot: number;
  preset_name: string;
  /** Changed since the last recall or store (unsaved); null = unknown. */
  modified: boolean | null;
  inputs: InputChannel[];
  outputs: OutputChannel[];
}

export interface Profile {
  input_count: number;
  output_count: number;
  preset_count: number;
  /** Its stored presets can be backed up and restored (known on the 408 and the 206). */
  preset_memory: boolean;
  peq_types: string[];
  slopes: string[];
  ratios: string[];
  freq_min_hz: number;
  freq_max_hz: number;
  freq_steps: number;
  q_min: number;
  q_max: number;
  q_steps: number;
  delay_sample_rate_hz: number;
  delay_max_ms: number;
  meter_floor_db: number;
  meter_clip_db: number;
}

/** Control ranges sent by the server (it still clamps every value it receives). */
export interface Limits {
  gain_db: [number, number];
  eq_gain_db: [number, number];
  attack_ms: [number, number];
  release_ms: [number, number];
  gate_release_ms: [number, number];
  hold_ms: [number, number];
  threshold_db: [number, number];
  gate_threshold_db: [number, number];
  knee_db: [number, number];
  channel_name_length: number;
  preset_name_length: number;
  speed_of_sound_m_s: number;
}

export interface Hello {
  type: "hello";
  client_id: string;
  name: string;
  /** The DSP this connection controls (an id of the `devices` message); null while the server
   * has none: another `hello` comes with the first one added. */
  device_id: string | null;
  /** This browser session's screen is locked (see App.lockScreen). */
  screen_locked: boolean;
  /** Logged in with the view code (`--view-pin`): sees everything, changes nothing. */
  read_only: boolean;
  /** The view code, for a full session (null: none, or this session is read-only). */
  view_pin: string | null;
  server_version: string;
  /** This socket's DSP is simulated in the server (`--dsp demo`). */
  demo: boolean;
  experimental: boolean;
  verified_kinds: string[];
  profile: Profile;
  limits: Limits;
  settings: Settings;
}

export interface Settings {
  meter_rate_hz: number;
  /** Length of the sliding period of the counters. */
  counters_window_s: number;
}

export interface Meters {
  seq: number;
  levels: (number | null)[] | null;
  clip?: boolean[];
  limit?: boolean[] | null;
  comp?: boolean[] | null;
  input_clip?: boolean | null;
}

/** What an indicator (CLIP, LIM, CMP) did over a period. */
export interface Activity {
  /** How many times it came on. */
  count: number;
  /** How much of the time with sound it was on. */
  percent: number;
  /** The same, for the stretches longer than 1 s alone: it stayed on, it did not flicker. */
  held_percent: number;
  total_s: number;
  /** The longest time it stayed on. */
  longest_s: number;
}

export interface ActivitySinceReset extends Activity {
  /** When it last came on. */
  last_at: number | null;
}

/** What a channel did over a period. Unix seconds. */
export interface PeriodCounters {
  peak_db: number | null;
  peak_at: number | null;
  /** For how long the channel had sound: what the percentages are of. */
  sound_s: number;
  clip: Activity;
  /** Outputs only. */
  limit: Activity | null;
  comp: Activity | null;
}

/** One channel, counted by the server from its meter polls. Times in Unix seconds. */
export interface ChannelCounters {
  /** Since then (the last reset): */
  since: number;
  /** Who reset it (null: nobody since the server started). */
  by: string | null;
  peak_db: number | null;
  peak_at: number | null;
  sound_s: number;
  clip: ActivitySinceReset;
  /** Outputs only. */
  limit: ActivitySinceReset | null;
  comp: ActivitySinceReset | null;
  /** Over the sliding period (`Settings.counters_window_s`), which a reset does not touch. */
  recent: PeriodCounters;
}

export interface Counters {
  inputs: ChannelCounters[];
  outputs: ChannelCounters[];
}

/** "locked": the DSP is locked with a code and waits for it (the `device.unlock` request). */
export type DeviceStatus =
  | "stopped"
  | "connecting"
  | "initialising"
  | "online"
  | "offline"
  | "locked";

export interface DeviceMessage {
  status: DeviceStatus;
  error: string | null;
  model: string;
  firmware: string;
  identity: string;
  /** False for a model this project has not verified on real hardware (DSP 206, 204). */
  model_tested: boolean;
  /** The preset file that stopped loading half-way, the outputs being left muted (`import.undo`
   * puts the settings from before it back, `import.keep` leaves them). */
  interrupted_import: string | null;
}

/** One DSP of the server, at a glance (the `devices` message; the device picker). */
export interface DeviceEntry {
  id: string;
  /** "host:port", or "demo" for a DSP simulated in the server. */
  target: string;
  demo: boolean;
  /** Added from the app (`device.add`): it can be removed, unlike those given at start. */
  removable: boolean;
  status: DeviceStatus;
  error: string | null;
  model: string;
  active_slot: number;
  preset_name: string;
  modified: boolean | null;
}

export interface ClientEntry {
  id: string;
  name: string;
  /** Logged in with the view code. */
  read_only: boolean;
  /** The DSPs this client has open (one per tab). */
  devices: string[];
}

/** Mute all: who muted every input, and how far it went on each DSP that has inputs to turn
 * back on (or is not muted yet). */
export interface MuteAllMessage {
  active: boolean;
  by?: string;
  /** Unix time, in seconds. */
  at?: number;
  /** muting: on its way; waiting: offline, muted when it is back; partly: some are back on. */
  dsps?: { id: string; status: "muting" | "waiting" | "muted" | "partly" }[];
}

export interface Change {
  path: string;
  value: unknown;
}

export interface ResultMessage {
  type: "result";
  req: number | null;
  ok: boolean;
  error?: string;
  message?: string;
  // preset.import: the preset's name; preset.import / preset.export / import.undo: what did not
  // carry over
  name?: string;
  notes?: string[];
  // preset.export: the preset file (.prs), base64
  filename?: string;
  data?: string;
  // changes: whether the stored preset is known, and what differs from it
  known?: boolean;
  changes?: import("./changes").UnsavedChange[];
  // presets.check: the presets of a backup file (error: why this one cannot be restored)
  presets?: { slot: number; name: string; error: string | null }[];
  // presets.restore interrupted: the preset that may be incomplete
  slot?: number;
  // device.add: the name the DSP got
  id?: string;
}
