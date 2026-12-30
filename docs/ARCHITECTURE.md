# Architecture

How tracks-dsp-controller is built: components, state, the command pipeline to the DSP, the simulator,
the client/server API and the security model. The device protocol itself is in
[PROTOCOL.md](PROTOCOL.md).

```
 phone ─┐                     ┌─────────────────────────────────────┐ TCP 9761/USB ┌─────────┐
 phone ─┼── HTTP + WebSocket ─┤  tracks-dsp-controller (1 process)  ├──────────────┤ DSP 408 │
 PC ────┘      (LAN only)     │  FastAPI · state · protocol         │ (sole client)└─────────┘
                              └─────────────────────────────────────┘
```

Each `--dsp` is a DSP to control; repeated, the same process controls several, one TCP or USB
connection each (§2, "DSPs"). One DSP is just the case n = 1.

## 1. Constraints

| Constraint | Consequence |
|---|---|
| Private LAN, no internet access at the venue | No CDN, no external fonts, no telemetry: every asset ships in the package. |
| Clients are computers, tablets and phones | Responsive layout, touch-safe controls, works at 360 px width. |
| DSP connected over Ethernet, or by USB to the server | TCP client, or USB HID (`device/usb.py`): the same frames either way, so only the transport differs. |
| Start with one command | One process serves the API, the WebSocket and the static UI. |
| No database | Presets live in the DSP; the server keeps only in-memory state. |
| The DSP drives a real sound system | A protocol-accurate simulator is used for development and tests; parameters not verified on hardware stay behind `--experimental`. |

## 2. Components

A single Python process, asyncio throughout.

```
src/tracks_dsp_controller/
  protocol/   pure, I/O-free: framing, checksum, value codecs, command builders, response parsers,
              config-blob map (offsets → model), protocol profile
  device/     asyncio transport (TCP, or USB HID in usb.py) · CommandPipeline (queue, coalescing, ACK/timeout) ·
              DeviceSession (init, polling, reconnect, resync)
  state/      Pydantic models of the device state · StateStore (authoritative mirror, revision
              counter, change events) · parameter registry (path → validator, encoder, opcode)
  server/     FastAPI app · auth (code, sessions) · DeviceManager (one Device per DSP) ·
              WebSocket hub (fan-out) · MuteAll · static file serving of the built UI
  simulator/  protocol-accurate fake DSP 408, 206 or 204 (asyncio TCP server), see §5
  tools/      CLI sub-commands: probe, proxy (frame logger)
  web/        built UI, generated from /web (`make web`), git-ignored
web/          Svelte 5 + TypeScript + Vite sources of the UI
android/      Android app: the built UI in a full-screen WebView (Kotlin, android/README.md)
```

Rules:

- `protocol/` imports nothing from the rest of the code base and does no I/O. The backend and
  the simulator share it.
- Only `DeviceSession` talks to the transport.
- No global singleton for the device: the server reaches each DSP through its `Device`
  (`server/devices.py`).
- The built UI is not in git. `make web` builds it for a clone; the Docker image, the executables
  and the APK build it themselves, in a Dockerfile stage or with `.github/actions/build-web` in CI.
  Without it, the server runs and `/` says how to build it.

### DSPs

`DeviceManager` (`server/devices.py`) holds one `Device` per DSP, in the order of the `--dsp`
options (one DSP is not a special case): its `DspSpec` (name, host, port,
front-panel ID, model; `usb[:SELECTOR]` in place of the host for a DSP on USB), `DeviceSession` and `StateStore`, and for a `demo` DSP (`demo` in place of
the address) its own in-process simulator. Real and `demo` DSPs can be mixed. Each DSP has its
own model detection, pipeline, reconnection and meter rate; a DSP that is offline does not
affect the others.

Clients can add DSPs while the server runs (`device.add`, up to 16 in all) and remove those
(`device.remove`); the ones given with `--dsp` are fixed. Added
DSPs are in memory only: a restart forgets them. A second DSP at the same address is refused (a
DSP accepts one connection). When a DSP is removed, its clients switch to the first one; a socket
still on it is closed with 4404 and gets the first one when it reconnects.

The server may have **no DSP**: started without `--dsp`, or after the last added one was removed.
Its sockets then have none: `hello.device_id` is `null` (with the base profile), no `snapshot`,
`device` or `meters` is sent, and the requests about a DSP are refused with `no_device`. The first
DSP added goes to every socket without one, which gets a new `hello`, `snapshot` and `device` on
the same connection; the last one removed takes them back to that state the same way. The UI shows
the form to add a DSP in place of the views that need one (`NoDsp.svelte`).

Each WebSocket controls one DSP, named in its URL (`/ws?device=NAME`; the first one when the name
is missing or unknown, and `hello.device_id` says which). Everything about a DSP (`hello`'s
profile, `snapshot`, `patch`, `meters`, `device`, `settings`) goes only to its sockets; the
`devices` message, the overview of every DSP, goes to every socket. Clients and the
screen lock belong to the server. Switching to another DSP in the UI opens a new socket,
so meters only flow for the DSP a tab shows. Parameters are not linked across DSPs.

## 3. State model

- The backend holds the **authoritative mirror** of the DSP state, read from the config blob at
  connect time and after every recall, link change or resync.
- Every parameter has a **path**: its dotted location in the JSON snapshot, with zero-based
  indexes, e.g. `outputs.3.gain_db`, `outputs.3.peq.2` (a whole band; partial objects are
  merged), `inputs.1.geq.17`, `outputs.5.matrix` (one boolean per input),
  `outputs.2.crossover.hpf`, `outputs.2.compressor`. Clients write with the same paths they use to
  apply patches. The registry (`state/registry.py`) maps each path to:
  1. a schema with units and bounds (clients send **physical units**: dB, Hz, ms);
  2. a quantiser (snap to the device's steps);
  3. an encoder that builds the frame;
  4. a coalescing key.
- `StateStore` keeps a monotonically increasing `rev`. Every change produces a `patch` with the
  new `rev`. A client that detects a gap asks for a full snapshot.
- Linked channels: the DSP applies a write to every member of a link group (except names and
  matrix), and the store mirrors that.
- **Unsaved changes.** `modified` says that the live setup differs from the stored preset. To say
  *what* differs, the session keeps a **reference**: a copy of the state right after a recall or
  a store, when the live setup and the stored preset are the same (reading a stored preset
  without recalling it is not verified on the 408: PROTOCOL.md §5.2). `state/changes.py` lists
  the differences one parameter at a time, each with the `set` that writes the stored value
  back. The reference is dropped when the active slot changes behind the session's back (front
  panel, reconnection to another preset): until the next recall or store the changes are not
  known. When every change is undone, `modified` turns false again.
- **Values out of range.** The DSP may hold anything (a damaged preset file loaded with another
  program). `state/convert.py` brings every value read into the state's range, so that one odd
  value never hides the whole DSP.
- **Counters** (`state/counters.py`, one `MeterCounters` per DSP): per channel, the highest level
  (of each second, for the sliding period), and for CLIP, the limiter and the compressor, how many times it came on, for how long in all and the longest at a stretch, and the percentage of the
  time with sound (level above −60 dBu), so that breaks do not water it down; and `held_percent`, the same for
  the stretches longer than 2 s alone (`HELD_S`). On music, a compressor that flickers, just under the limit, can be
  on most of the time: only the held stretches tell it from one that stays on. Two periods: since the channel's last reset, and a sliding one
  (`counters_window_s`, 10 s to 1 h, 1 min by default, a setting of the DSP shared by its clients), which a reset does
  not touch. Fed by every meter poll, whether or not a client is connected. A stretch is a run of
  polls with the indicator on; the count is the number of stretches, not of polls. The stretches of
  the last hour are kept, so a longer period shows the past at once; one that began before the period
  counts for its part inside it. A sampled count all the same: what happens between two polls is not
  seen, and a faster meter rate can tell apart clips that a slower one sees as one. Time without
  meters (the DSP away for more than 2.5 s) is not counted and ends a stretch. A preset recall or a
  reconnection keeps the counters; another model, or a restart of the server, starts them again.
- Parameter kinds not yet verified on a DSP 408 are left out of `HARDWARE_VERIFIED` in the
  registry. On a real DSP they are refused unless `--experimental` is given. On a `demo` DSP,
  everything is enabled.

## 4. Command pipeline

The DSP handles one request at a time ([PROTOCOL.md §1](PROTOCOL.md)), so all traffic goes
through a single queue (`device/pipeline.py`):

1. **Coalescing.** A pending write for an existing key replaces the queued value in place. A
   fader dragged by three clients therefore produces at most one frame in flight and one pending
   frame per key. For this to work, the WebSocket handler does not wait for a `set` to be
   acknowledged before reading the client's next message: each `set` runs as its own task (in
   order, since a write reaches the queue without yielding), so the values of a drag reach the
   queue while the previous one is in flight. The long requests (preset recall, store, import
   and export, link changes, resync) run as tasks too: a preset import with a store, or a recall
   behind a slow link, lasts longer than the client's 12 s silence limit, and the client's
   pings must still be answered meanwhile (meters stop during an exclusive sequence).
2. **Priorities.** Writes come before meter polls, but when the meter period has elapsed the next
   free slot goes to a poll, which guarantees the configured rate (and at least 1 Hz). After a
   poll, a waiting write goes first: on a slow link a poll can outlast the meter period, and
   back-to-back polls would starve the writes. An **urgent** request (the Mute all) goes ahead
   of every queued write and of a due poll; a queued write of the same key (an unmute of that
   input) becomes it and moves forward with it.
3. **Barriers.** Preset recall/store, link changes and resync are exclusive sequences with long
   timeouts. Writes received in the meantime wait in the queue. A sequence that fails half-way
   (no answer, a wrong answer) leaves the DSP in an unknown state: the session drops the
   connection, so it reconnects and re-reads everything instead of showing a guess.
4. **ACK handling.** An adaptive timeout and one retry. On failure, the server reports an error
   and re-reads the configuration in the background (the DSP may have applied the write without
   its ACK getting through); after three consecutive failures, or a timeout with no frame at all
   from the DSP for 8 × the timeout floor (4 s), it reconnects.
5. **Ordering.** The state store is updated, and the patch broadcast, **after** the DSP
   acknowledges the write, so every client converges on what the device accepted.
6. **Pacing the guests.** A config read keeps everything else waiting. The exports of read-only
   sessions share one, at most every 10 s (reused when nothing changed since), so that a guest
   cannot hold up the writes and the meters.

**Preset recalled on the DSP's front panel.** The DSP tells nobody, and the state shown is then
the old preset's: a write merged with it, or a store, would put the old settings over the new
ones. The session asks for the active preset (`14`) every `active_slot_poll_s` (profile, 1 s),
before a write when it was last seen more than 0.5 s ago (on a slow link: 10 round trips, 5 s at
most), and at the start of a store, a link change and an import. When it is not the one shown,
the request is refused (`preset_changed`), nothing is sent, and the config is read again: at
once, then 4 s later, when a recall must be over. A **value** changed on the front panel is not
seen this way, only by a config read (*Re-read from device*, `--resync-interval`).

**Import cut half-way.** The outputs are muted during an import, so losing the DSP then leaves
them muted, with part of the preset loaded. The session keeps the config read before the import;
the request fails with `import_interrupted`, and once the DSP is back `device.interrupted_import`
makes the UI offer to put that config back (`import.undo`, the same sequence as an import) or to
leave the DSP as it is (`import.keep`). Nothing is written without that answer: someone may have
taken over on the DSP itself meanwhile. The offer ends with a recall, a complete import, another
preset on the DSP, or when nothing (or everything) had reached the DSP. It is lost if the server
stops.

At each connection the session first reads the device's identity (handshake and `13`, on the
profile's address, then on `01` and `02`) and picks the model's protocol profile (DSP 408, 206
or 204, `--model auto`); with `--model 408|206|204` it refuses a device reporting another model.
When the model changes, every client of that DSP gets a new `hello` with the channel counts, then
a snapshot.
The parameters verified on the 408 are enabled on the 206 and 204 as well (same commands and
records); `device.model_tested` tells the UI that this project has not tested the model.

The device session goes through `connecting → initialising → online ↔ offline`. It reconnects
with exponential backoff (1 s → 30 s) and re-reads the full state after reconnecting. An error
nobody foresaw is no exception: it is logged in full, shown in the status, and the session tries
again.

**DSP locked with a code** (PROTOCOL.md §5.1). When the `0x2c` reply has the lock flag
(`lock_flag_byte` of the profile), the init sequence gives the DSP its code (`0x2d`) before going
on. The code comes from `#CODE` in `--dsp` / `TDSP_DSP`, or from a client (`device.unlock`), and
is then kept in memory for the reconnections. Without a code, or when the DSP refuses it, the
session closes the connection (the DSP stays free for its editor) and waits in `locked`: it
does not try again by itself, so a wrong code is never replayed in a loop. A code entered
meanwhile starts a new connection with it; the request is answered once the DSP accepted it and
the session is reading it, or with `wrong_code` after a 2 s delay (slows guessing). A refused
`#CODE` is dropped. The code is never sent to clients nor logged.

**Backup of the stored presets** (`device/backup.py`, PROTOCOL.md §7.2). `presets.backup` reads the
record of each user preset in the DSP's settings memory and returns a ZIP of `.prs` files
(`protocol/backup_file.py`), without recalling anything. `presets.restore` writes the chosen ones
back, 50 bytes at a time, then reads each one again and compares.

- Both send one request at a time through the pipeline rather than in an exclusive sequence: they
  can last minutes, and the meters, the writes and the *Mute all* must go on meanwhile. One backup or
  restore runs at a time (`presets_busy`); the preset being written can be neither recalled nor
  stored.
- An answer to `19` does not say which address it holds. A preset read while a request timed out or
  while a preset was stored is read again, and kept only if the read was clean or two reads agree.
- A file is checked whole before anything is sent, every value like in an import. The live setup and
  the active preset do not change. If the active preset is rewritten, it becomes the reference of the
  unsaved changes (§3).
- A restore cut half-way leaves one preset that may mix old and new settings: the error
  `restore_interrupted` names it (`slot`), and restoring the same file again repairs it. The live
  setup is not concerned. It goes on when the client that asked for it leaves.
- Both are behind `--experimental` on a real DSP (`preset_backup`, `preset_restore`) until verified.

### Unstable link to the DSP

The DSP may sit behind a Wi-Fi bridge, a VPN or a congested network, where the round trip
varies and can exceed the 0.5 s that a DSP on the LAN needs.

- **Adaptive timeout** (`device/rtt.py`): as in TCP (RFC 6298), the timeout follows the smoothed
  round trip plus four times its variation, between a floor (`command_timeout_s`, 0.5 s, or
  `--command-timeout`) and a ceiling (`command_timeout_max_s`, 5 s). A timeout doubles it until
  the next clean answer, so a link that suddenly got slower is caught up with in a request or
  two; a slow command (recall, store) adds the profile's `slow_command_timeout_s`.
- **Late answers** (`device/transport.py`): responses carry no request tag, so an answer that
  comes after its request timed out could be taken for the next request's (a config page or a
  preset name for another one). After a timeout, the next *different* request first waits for
  the owed answer and drops it (up to as long again as the timeout); a retry of the *same*
  request takes it as its own, without a round-trip sample (Karn's rule).
- **Dead link**: late answers are signs of life. Only when nothing at all arrives for 8 × the
  timeout floor does the pipeline give up and the session reconnect.
- **Stopping**: cancelling a task never swallows the canceller's own cancellation
  (`aio.cancel_and_wait`), so a stop during a reconnection always ends.

### USB

A DSP on USB (`--dsp usb`, `device/usb.py`) is a HID device (VID `0168`, PID `0821`, no driver)
whose 64-byte reports carry the same frames as TCP, one per report, padded with zeros
([PROTOCOL.md §1](PROTOCOL.md)). `UsbConnection` is a `DspConnection` whose `_open()` returns a
`ReportStream` instead of a socket: frames go out as reports (report ID 0, zero padding), the
input reports come back as a byte stream without their padding, and the rest (framing on `LEN`,
the pipeline, the session, the reconnection) does not know which link it uses. An unplugged
cable reads as a closed connection, so the session reconnects as after a network drop, and
finds the DSP again when it is plugged back in.

- **Linux**: the `/dev/hidraw*` node, read from the event loop (`add_reader`, one `read` = one
  report), with no extra package. It is opened with an exclusive `flock`, so a second instance
  of the app gets "in use by another program" instead of interleaving its frames.
- **Windows, macOS**: the `hidapi` package (a platform-gated dependency, bundled by PyInstaller
  in the Windows executable); a thread reads the reports.
- The DSPs are found from sysfs (Linux) or `hid.enumerate` and sorted by path, which gives the
  numbers of `usb:N`; `tracks-dsp-controller usb` lists them.
- The tests fake a hidraw node with a `SOCK_SEQPACKET` socket pair (it keeps report boundaries)
  backed by the simulated device: the simulator itself has no USB side.

### Client behaviour

- **Optimistic UI.** Controls move immediately and send values throttled to ~20 Hz while being
  dragged. While the user drags, server patches for that control are ignored; on release, the
  control keeps the released value until the server reports it (or 2 s pass), then follows the
  server again. Following the patches of the values sent during the drag would replay the
  movement.
- **Rejected writes** (validation, screen lock, device error) restore the server value and show
  a toast.
- **Link to the server** (`app.svelte.ts`). The client sends a `ping` every 4 s; with nothing
  received for 12 s (not even the `pong`), the link is presumed half-open (Wi-Fi lost, phone
  asleep) and dropped at once instead of waiting for the browser's own timeout. A connection
  attempt that hangs is given up after 8 s. It reconnects with a jittered backoff (0.5 s → 5 s),
  at once when the page is shown again or the network comes back, and on the banner's
  *Retry now*; it then gets a fresh snapshot. A hidden tab's timers are throttled, so its
  silence is judged only when it is shown again (a ping, then 5 s for the answer).
- If the session is gone (server restart), the server accepts the WebSocket and closes it with
  4401 (a close before the handshake reaches the browser as a bare 1006), and the client shows
  the login screen. Every third failed attempt it also asks `/api/session`, for proxies that
  hide the code.
- **Disconnected = read-only.** While the link to the server or the server's link to the DSP is
  down, a banner says which one (`ConnectionBanner.svelte`, after a 1.5 s grace so that a quick
  reconnection does not flash it), every control is disabled, the meters are cleared (no stale
  levels or a "fine" DJ light) and a request is refused at once instead of being lost.
- A fader only moves on a drag that starts on its knob, so scrolling never moves a fader.
- **Graduations** of the sliders and faders (`web/src/lib/ticks.ts`, `Ticks.svelte`): round values
  on the slider's own scale, as dense as the measured length of its track allows. Narrow strips and
  the graphic EQ have marks without numbers; Params › Delay draws its common time axis instead.
- **Channel page** (`ChannelsView.svelte`): two layouts of the same sections, picked from the room
  measured for the page (`deskLayout` in `web/src/lib/desk.ts`). On a computer or a large tablet,
  `ChannelDesk.svelte` shows every setting at once, without scrolling or tabs: the channel's strip
  (`LiveStrip.svelte` with `page`), the response graph and the level history, which take the height
  left, and the other cards. It needs 1520 × 980 layout px; with less, the whole page is reduced to
  fit, down to 62 %. The reduction is a CSS transform, not a `zoom`: every browser measures a
  transformed element in screen px, so `pointIn` and `layoutScale` hold. A `position: fixed` element
  inside is then placed in the page, not in the window. Smaller, `ChannelDetail.svelte` is a
  scrolling column of cards that fold. The context of `setDeskLayout` (`web/src/lib/layout.ts`)
  tells the shared sections to fill their card instead of using a fixed height. The layout does not
  change while a text field has the focus: the on-screen keyboard shrinks the page (Android app), and
  the field would be removed. Only the routing of a merged group of more than four outputs scrolls,
  in its card.
- **PEQ on the response graph** (`ResponseGraph.svelte`, on the channel page and, one graph per
  channel, in Params › EQ): every band has a marker, greyed when it does nothing (off, a peak or
  shelf at 0 dB, or the whole EQ bypassed). A drag that starts on a marker sets the band's frequency (x, snapped to the
  device's log steps) and, for peak and shelf bands, its gain (y, 0.1 dB steps); the dB scale is
  frozen during the drag. The mouse wheel over a marker steps its Q (not passive there, so the
  page does not scroll; elsewhere the wheel scrolls). Same optimistic scheme as the faders: a
  local preview, writes throttled to 10 Hz, back to the server's values once it has them. A
  channel's graph and bands share one card (`EqChannel.svelte`, on both pages); one band is always
  selected, by its tile or by its marker, and its settings (`BandEditor.svelte`) stay shown under
  the tiles.
- **Size on a computer** (`web/src/app.css`, `web/src/lib/zoom.ts`): with a mouse or trackpad the
  interface is reduced to 80 % (CSS `zoom` on the root element); touch screens keep the full size,
  for the fingers, and so does the DJ light screen, read from a distance. Under that zoom, pointer
  events and `getBoundingClientRect()` are in screen px but SVG coordinates, `clientWidth` and
  `scrollLeft` are in layout px (convert with `pointIn` / `layoutScale`), and viewport units must
  be divided by `--zoom`. A browser that measures zoomed elements the old way keeps the full size.
- **Scrollbars** (`web/src/app.css`): with a mouse or trackpad they are thin and in the app's
  colours; touch screens keep their own, and show none under the rows of chips
  (`ChipBar.svelte`). The tab rail is widened by its scrollbar's measured width (`--bar` in
  `App.svelte`), so that it never covers the tabs.
- **Level history** (`web/src/lib/history.ts`, `LevelHistory.svelte` on the channel page): each
  browser keeps the meter frames it receives for 5 minutes, in memory, for every channel; the
  server stores nothing. The Live strips and the All-in-one columns show its last minute under the
  channel's name, with the marks of CLIP, LIM and CMP on top (`MiniHistory.svelte`). The panel of Live's channel picker turns it off there, and the frequency response under
  it (`web/src/lib/liveoptions.svelte.ts`, per browser). It starts empty when the page is loaded or another DSP is picked, and the
  curve is cut where the meters stopped.
- **Peaks** (`web/src/lib/peakhold.svelte.ts`, `web/src/lib/counters.ts`): every meter has a white
  line at the highest level of the last 3 s, computed by the browser, and a pink one at the highest
  level since the last reset, from the server's counters (§3), hidden while the white one is at or
  above it. The CLIP indicator of the channel page
  and of All-in-one gives the number of clips since the reset; the Live indicators give the percentage of the
  sliding period, with an outline when CMP or LIM was held in it. `PeaksView.svelte` (More › Peaks) is
  one table of every channel, over one period at a time (`peaksview.svelte.ts`, remembered per browser);
  a tap on a row unfolds both (`ChannelCounters.svelte`, also on the channel page). `PeriodSelect.svelte` sets the length of the
  sliding period, there and in Settings. With *Merge linked channels*, a group shows the highest value of its members, not their
  sum: they clip together.
- **Signal path** (`web/src/lib/chain.ts`, `SignalChain.svelte` at the top of the channel page): the
  blocks a channel's signal goes through, in the order of [PROTOCOL.md §8](PROTOCOL.md), up to the
  outputs for an input, from the inputs for an output. A block that changes the signal is lit, with
  its main setting; a tap only opens that setting in Params (`BLOCK_PARAM`; mute and phase
  are on the strips of Gain), with the channel in view, and “back” returns to the channel.
- **Dynamics that are off** (`activeThresholds` in `web/src/lib/summary.ts`): a compressor at 1:1 or
  with its threshold at +20 dBu, a limiter with its threshold at +20 dBu. The Live meters and the
  level history then do not mark their threshold; the CMP/LIM line of the Live strips stays.
- **Delay range** (`web/src/lib/delayrange.svelte.ts`): the delay sliders end at a range set in
  the browser with a zoom (`DelayZoom.svelte`: − / + from 2 ms to the DSP's maximum on a 1-2-5
  scale, or auto: the delays set, 10 ms at least), not always at the DSP's 680 ms. In auto the
  axis does not move during a drag; a delay beyond the range disables its slider, so that touching
  it cannot shorten the delay by accident. − / + and typed values keep the whole range.
- **Routing** (Params › Routing, `Matrix.svelte`, geometry in `web/src/lib/patchbay.ts`): a patch bay, drawn from
  computed positions. Each output's box also shows the inputs it receives, as small boxes with
  their name and colour. A drag or two taps connect; disconnecting takes two steps (the cable, then
  its ✕) because it cuts the sound, or a right or middle click with a mouse. The DSP takes an output's whole mask, so a change made before
  the previous one is confirmed starts from the mask already sent. Above it, `RoutingGrid.svelte` shows the
  same routing as a grid (inputs in rows, outputs in columns), where one tap connects or
  disconnects. It has no state of its own: both views draw the same masks and send changes
  through the same function, so they always agree. A three-position switch
  (`PositionSwitch.svelte`) shows the cables, both (default) or the matrix, per browser
  (`web/src/lib/routingview.svelte.ts`).
- **Dynamics curves** (`web/src/lib/dynamics.ts`, `DynamicsGraph.svelte`): level in → level out of
  the compressor, the limiter (textbook soft knee) and the inputs' gate (nothing out below the
  threshold), computed from the settings. The DSP's own knee and what its closed gate lets through
  have not been measured, and attack, hold and release do not show on a static curve.
  The channel page of a large screen has one graph for the compressor and the limiter, zoomed in on
  what they change (`dynZoom`): inputs up to full scale, outputs up to just above the curves, and
  below, where out = in, 40 dB more on a tighter scale. A point follows the signal on the curve. An
  output meter reads after the dynamics, so `chainPoint` works the input level out from the curve; on a
  flat part (limiter, ratio of 1:10 or more) many inputs give the same output: the point stays at the
  corner. A level above the curve is one that the attack lets
  through: the point is then on the line out = in (the input is at least that). Otherwise attack and
  release are ignored. The other graphs keep a
  scale that several channels share, to compare them side by side.
- **Channel colours** (`web/src/lib/colors.ts`): fixed by position (inputs and outputs have
  their own palettes), shown on strips, chips, headers, the response graph's overlays and the
  link groups. Linked channels take the colour of the lowest-numbered channel of their group.
- **Languages** (`web/src/lib/i18n/`): one catalogue of strings per language (`en.ts` is the
  reference; `fr`, `de`, `ru`, `zh` have the same keys, enforced by their type and by
  `i18n.test.ts`), bundled with the app. `t()` fills `{placeholders}`, `tn()` picks the plural
  form of the language (`Intl.PluralRules`), `th()` keeps the catalogue's `<strong>` / `<em>`
  markup and escapes the values. The language follows `navigator.languages` until one is picked
  (Settings, login screen, Help), then `localStorage`; the page's `lang` attribute follows it.
  The server's messages stay in English: the UI words its `result` error codes itself
  (`App.errorText`), and shows the English `message` only as the detail of `invalid`. Units, DSP
  terms (PEQ, HPF, dBu, CLIP, U01) and user data (channel and preset names) are not translated.
  The in-app help (`HelpXx.svelte`) names buttons and tabs as that language's UI does.
- **Merge linked channels** (Settings, per browser; `web/src/lib/links.svelte.ts`): every view
  except Params › Link and Routing shows a link group as its lowest-numbered member, labelled with
  all members ("Out 1+5", "SubL / SubR"). Writes go to that member and the DSP applies them to
  the group; names and routing, which links do not share, keep one control per member. Meters
  show the loudest member; an indicator is lit if any member's is.

### Multi-client rules

- Each client has a display name, chosen at login; it cannot be changed during the session.
- Any number of clients see the same state. The **last writer wins**: writes are
  applied in arrival order and the result goes to every client, the sender included.
- **Mute all** (`mute_all`, `server/mute.py`) mutes every input of every DSP with urgent writes
  (§4). The inputs, because their meters read before the mute: what comes in stays visible. Any
  full session may, but not from a locked screen: a device left alone must not cut the sound.
  It is an action, not a mode: nothing is refused afterwards.
  - The server remembers which inputs it turned off, per DSP, and tells every client
    (`mute_all`) until none is left: turned back on together (`mute_all.restore`) or one
    by one, or left to a preset loaded since (`Snapshot.preset_loaded`).
  - A DSP that is offline, or lost meanwhile, is muted when it is back. A recall under way ends
    first, then the inputs are muted; the mutes are sent again until every input is muted, since
    a recall can also slip in between two of them.
  - An unmute that was waiting for its turn is refused, so that it cannot undo the Mute all.
  - In memory only: after a restart of the server, the inputs are turned back on by hand.
- The **screen lock** makes one browser session (all its tabs) read-only,
  the screen staying readable, until *Unlock screen* and the access code, for a device left
  unattended. The UI also freezes the view: tabs, sub-tabs, the channels shown and the browser's
  back button do nothing (`nav`, `ChipBar`, `ChannelSelection`). The server keeps it on
  the session (`ClientSession.screen_locked`), so a reload stays locked, and refuses every
  request of that session except `screen.unlock` meanwhile (`screen_locked` error); the code is
  checked with the login's rate limit.

## 5. Simulator

A fake DSP that the backend cannot tell apart from the device, as far as the protocol is known.
It plays a DSP 408 by default, or a 206 or 204 (`--model`, `simulator/models.py`): the model
selects a built-in protocol profile (§6) and the bytes of the init replies. The 206 follows
captures of a real device, the 204 the notes of an app tested on one ([PROTOCOL.md §10](PROTOCOL.md)).

- An asyncio TCP server (default port 9761). It reuses `protocol/` to decode requests and encode
  responses.
- It holds a full device state (20 presets plus F00, live config) and answers every implemented
  opcode: init sequence, config pages, preset recall/store, parameter writes with ACKs, links,
  meter polls. Each TCP connection needs its own init sequence, as on the 408.
- Meters are synthetic and scriptable per input (`music`, `steady`, `noise`, `silence`). No audio is
  computed: a signal is a power per third-octave band. `simulator/music.py` plays a club track
  (124 BPM; intro, breaks, builds and drops, about 4 min 20, looped) as a pure function of time;
  odd inputs (In A, C) get its left channel, even ones (In B, D) its right one.
  `simulator/filters.py` applies the live config to the bands (crossovers, PEQ, graphic EQ, with
  the formulas of the UI's graphs), so a sub output follows the kick and a high output the hats;
  the output compressor and limiter hold the level, with their attack and release (as time constants,
  applied at each meter poll: the DSP's own definition has not been measured). The input gate is not
  simulated, and the input meter reads before the input's filters (not verified).
- Fault injection: latency, dropped responses, malformed frames, NaN meters, disconnects, slow
  recall/store, a second TCP client queued until the first leaves (as on a 408; or accepted,
  refused, kicking the first), reads unanswered on a connection left idle for 6 s.
- It loads the same protocol profile as the backend (§6) and logs every frame it receives, so the
  official editor can be pointed at it to capture its requests ([captures.md](captures.md)).
- It runs as a **separate process**, `tracks-dsp-controller sim` (also installed as
  `tracks-dsp-sim`), reached over TCP like a real DSP, so tests cover the real network path. A
  **`demo` DSP** (`--dsp demo`) runs the same simulated device inside the backend process.

## 6. Protocol profile

Every protocol detail that is not certain is a field of a `ProtocolProfile`
(`protocol/profile.py`, defaults in `protocol/profiles/default.toml`): meter decoder, slots and
tail bytes, frequency step count and Q scale, delay sample rate, compressor and limiter layouts,
slope table, device address, channel counts, config pages, addresses of the stored presets, command
timeouts, active preset
polling. Other models are
small files layered on top of the 408 defaults (`dsp206.toml`, `dsp204.toml`,
`load_profile(model=...)`); the config blob layout follows the channel counts
(`ConfigLayout` in `protocol/config_map.py`). Verifying something on hardware changes profile values
and test fixtures, not the architecture. The profile can be overridden with `--profile file.toml`.

## 7. Client ↔ server API

HTTP (JSON):

| Method | Path | Body / result |
|---|---|---|
| `POST` | `/api/login` | `{pin, name?}` → sets the `session` cookie (HttpOnly, SameSite=Strict) and returns `{client_id, name, read_only, token}` (the token, for a frontend on another origin); errors `{error, message}`: 401 `wrong_code`, 429 `rate_limited`, 403 `default_code` (§8) |
| `POST` | `/api/logout` | Clears the session (cookie or bearer token) |
| `GET` | `/api/session` | `{authenticated, client_id, name}` (cookie or bearer token); 401 when not logged in |
| `GET` | `/api/health` | `{status, device_status, devices, version, demo}`, no auth (Docker healthcheck); `device_status` is the first DSP's (`null` without a DSP), `devices` lists `{id, status, demo}` of each, `demo` is true when every DSP is simulated |
| `GET` | `/` and assets | The single-page app; static files need no auth, all data goes through the authenticated WebSocket |

WebSocket `/ws?device=NAME` (`device` picks the DSP, §2). Authenticated by the cookie, with an
`Origin` check, or by the token offered as the subprotocol `tdsp.token.<token>` next to `tdsp`,
which the server selects (from any origin; not in the URL, which uvicorn logs).

**Another backend.** The login screen has a *Server* field: by default the server that served
the page, else the last one chosen (`web/src/lib/backend.ts`, remembered in the browser with the
recent ones). On the page's own origin the cookie is used; on another one (a frontend embedded
in an app, or served by another server) the login's token, kept per server in `localStorage`,
goes in `Authorization: Bearer` and in the WebSocket subprotocol. The server answers CORS for
any origin, without credentials, Private Network Access included. When the frontend's version
(the Android app's, else the page's own server) and the server's differ in their
minor number, a toast says so; the login goes on. A page served over https cannot reach an
http:// server (mixed content): the login says so.
JSON messages `{type, ...}`:

| Direction | Type | Payload |
|---|---|---|
| S→C | `hello` | `client_id`, `name`, `device_id` (the DSP of this socket; `null` while the server has none, §2), `screen_locked`, `read_only` (logged in with the view code), `view_pin` (the view code, for full sessions; else null), `server_version`, `demo` (this DSP is simulated), `experimental`, `verified_kinds`, `profile` (channel counts, PEQ types, slopes, ratios, frequency/Q/delay ranges), `limits`, `settings` |
| S→C | `snapshot` | `rev`, full `state` (device info, presets, channels, `modified`: the live setup changed since the last recall or store, `null` when unknown) |
| S→C | `patch` | `rev`, `changes: [{path, value}]`, `origin` (client_id or `device`) |
| S→C | `meters` | `seq`, `levels` (12 values in dB or `null`; the whole field is `null` when the poll failed), `clip` (12 bools), `limit` (8 bools or `null`), `comp` (8 bools or `null`), `input_clip` |
| S→C | `counters` | `inputs`, `outputs`: per channel (§3) `since` and `by` (when and by whom it was last reset; `null`: nobody), `peak_db`, `peak_at`, `sound_s` (the time with sound, what the percentages are of), then `clip`, `limit`, `comp`: `{count, percent, held_percent, total_s, longest_s, last_at}` since that reset, and `recent`: `{peak_db, peak_at, sound_s, clip, limit, comp}`, each of the last three `{count, percent, held_percent, total_s, longest_s}`, over the sliding period. Unix times; `limit` and `comp` are `null` on an input. Whole each time; sent on connect, then once per second at most, when something changed |
| S→C | `device` | `status` (`connecting`, `initialising`, `online`, `offline`, `locked`: waits for its code, `stopped`), `error?`, `model`, `firmware`, `identity`, `model_tested`, `interrupted_import` (name of the preset file that stopped loading half-way, §4; else `null`) |
| S→C | `devices` | every DSP: `{id, target, demo, removable, status, error, model, active_slot, preset_name, modified}` (`removable`: added with `device.add`; sent on connect and when one of these changes) |
| S→C | `mute_all` | Mute all: `active`; while there is something to restore, `by` (a name), `at` (Unix time) and `dsps`: `[{id, status}]`, `status` being `muting`, `waiting` (offline: muted when it is back), `muted` or `partly` (some inputs are back on). Sent on connect and on every change |
| S→C | `shutdown` | `by`: the server was shut down from Settings; the UI stops reconnecting and shows it |
| S→C | `screen_lock` | `locked` (to every tab of the session) |
| S→C | `settings` | `meter_rate_hz`, `counters_window_s` (the sliding period of the counters, §3), both of this DSP; sent on change |
| S→C | `clients` | list of `{id, name, read_only, devices}` (the DSPs it has open) |
| S→C | `result` | `req`, `ok`, extra fields of some requests (`preset.import`: `name`, `notes`; `preset.export`: `filename`, `data`, `notes`; `import.undo`: `notes`; `presets.backup`: `filename`, `data`, `notes`; `presets.check`: `presets`; `presets.restore`: `notes`; `changes`: `known`, `changes`; `device.add`: `id`), `error?` (`screen_locked`, `read_only`: a read-only access (view code), `wrong_code` (also a DSP code the DSP refused), `not_locked`, `name_taken` and `device_exists` (`device.add`), `rate_limited`, `invalid`, `experimental`, `no_device` (the server has no DSP), `preset_changed` (another preset was recalled on the DSP itself: nothing was sent, §4), `import_interrupted` (§4), `device_offline`, `device_timeout`, `internal` (unexpected error, in the server's log)), `message?` |
| S→C | `progress` | `req`, `done`, `total` (presets): how far the client's own `presets.backup` or `presets.restore` is |
| S→C | `pong` | `req` |
| C→S | `set` | `req`, `path`, `value` |
| C→S | `preset.recall` | `req`, `slot` |
| C→S | `preset.store` | `req`, `slot` (1–20), `name` |
| C→S | `preset.import` | `req`, `data` (a `.prs` file of the official editor, base64, 16 KB max), `slot?` and `name?` to store it too. The whole file is checked before anything is sent; then one exclusive sequence (PROTOCOL.md §7.1): outputs muted, links undone, the parameters that differ written, links set again, outputs unmuted, config re-read and compared. `notes` lists what did not load exactly |
| C→S | `preset.export` | `req`; the config is re-read and returned as a `.prs` file (`filename`, `data` in base64). Allowed to a read-only session, which may wait up to 10 s (§4) |
| C→S | `import.undo` / `import.keep` | `req`; after an import cut half-way (§4): put back the setup from before it, or leave the DSP as it is |
| C→S | `presets.backup` | `req`; every stored user preset in one file (`filename`, `data`: a ZIP in base64), without a recall (§4). Fails with `preset_memory` on a model or a firmware whose memory is not the one known |
| C→S | `presets.check` | `req`, `data` (a backup, base64, 256 KB max); its `presets`: `[{slot, name, error}]`, `error` saying why one cannot be restored. Nothing is sent to the DSP |
| C→S | `presets.restore` | `req`, `data`, `slots` (1–20); writes these presets of the backup, each to its own slot (§4). `restore_interrupted` gives the `slot` that may be incomplete |
| C→S | `changes` | `req`; the unsaved changes (§3): `known` (false when the stored preset has not been seen since the server started), `changes`: `[{path, before, after, revert}]`, `revert` being the `{path, value}` of the `set` that undoes it, or `null`. Allowed to a read-only session |
| C→S | `counters.reset` | `req`, `channels?` (paths such as `outputs.3`; all of them if absent); starts these counters of this DSP again, for every client (not the sliding period). Refused to a read-only session and on a locked screen |
| C→S | `mute_all` | `req`; mute every input of every DSP. Refused to a read-only session and on a locked screen. Answered at once: the `mute_all` messages tell how far it went |
| C→S | `mute_all.restore` | `req`; turns back on the inputs that it turned off; fails (`device_offline`…) if a DSP cannot, whose inputs then stay to restore |
| C→S | `server.shutdown` | `req`; every client gets `shutdown`, the connection to every DSP is closed, then the process exits (code 0) |
| C→S | `screen.lock` / `screen.unlock` | `req`; `pin` (the access code; the view code unlocks a read-only session only) to unlock |
| C→S | `settings.set` | `req`, `meter_rate_hz?` (clamped to 1–10), `counters_window_s?` (an integer, clamped to 10–3600); this DSP's, one of them at least |
| C→S | `resync` | `req` |
| C→S | `device.unlock` | `req`, `code` (4 digits or letters A-Z); gives this DSP its code while it is `locked` (§4). Any full session (nothing is written to the DSP); answered when the DSP accepted it, or `wrong_code` / `not_locked` |
| C→S | `device.add` | `req`, `address` (as in `--dsp`: `HOST[:PORT][/ID]`, `demo`, `usb[:N]`), `name?` (else `dsp`, `dsp2`…), `model?`, `code?`; the server connects to one more DSP. Answers `id` at once, before the DSP is online |
| C→S | `device.remove` | `req`, `id`; disconnects from a DSP added with `device.add` and forgets it. Same rights |
| C→S | `link.set` | `req`, `side` (`inputs` / `outputs`), `groups` (lists of channel indices; channels in no group are unlinked) |
| C→S | `ping` | heartbeat every 4 s; answered by `pong` (any message proves the link alive) |

`web/src/lib/types.ts` mirrors these messages and `state/models.py`.

## 8. Security model

The threat model is a trusted private LAN; the goal is to stop casual or accidental access.

- One shared code (`--pin`, or `TDSP_PIN` so that it does not show in `ps` or
  `docker inspect`); a warning is logged while the default `0000` is in use. That code, known to
  everybody, is refused (`default_code`) to a login from another origin, the Android app's
  excepted: any website open in a browser of the LAN could otherwise drive the DSP. This does not
  cover DNS rebinding; only a code of one's own does.
- A view code (`--view-pin`, `TDSP_VIEW_PIN`, different from `--pin`; unset: a random 6-digit
  code made at start, printed and sent in `hello` to full sessions; `off`: none) opens
  **read-only sessions**: the WebSocket hub only accepts `changes`, `preset.export`
  and the screen lock from them (`READ_ONLY_TYPES`) and answers anything else with the error
  `read_only`, whatever the UI shows. The view code does not unlock the screen of a full
  session. Logins with either code share the rate limit.
- Sessions are random 256-bit tokens kept in memory; they end on logout or server restart. To
  exclude someone, restart the server with another access code.
- Login rate limit: 5 failures per IP, then a 30 s cool-down; the screen unlock shares it. Only the
  access code clears the failures: the view code does not, or a guest could send it between two
  guesses and try every access code.
- With the cookie, the WebSocket `Origin` must match the `Host` header (no cross-site WebSocket
  hijacking); the cookie is `SameSite=Strict`.
- A frontend on another origin uses the login's token instead, sent explicitly (bearer header,
  WebSocket subprotocol). CORS is open to **any origin** without credentials (owner's choice,
  so that any app or server can embed the UI): a page on another site can then try codes
  against the server, within the login rate limit. The default code is refused to it (above).
- The server validates, clamps and quantises every value; it never trusts client ranges or name
  lengths (a preset name over 14 characters can crash the DSP firmware).
- The app is always served over HTTP (`--port`, 8080). `--https` adds HTTPS on a second port
  (`--https-port`, 8083; `server/listener.py`), which must differ. HTTP does not redirect to HTTPS
  (owner's choice): the access code travels in clear there. HTTPS uses `--https-cert` /
  `--https-key`, else a self-signed certificate (`server/tls.py`: EC P-256, for this machine's
  names and addresses plus `--https-names`, generated offline with `cryptography`, kept in
  `--https-dir` with a private key file, renewed when it expires or a name is missing, so a
  browser's exception survives restarts).
  On the HTTPS port, each connection's first byte is peeked: `0x16` (a TLS handshake) goes to
  uvicorn over TLS, anything else (the address typed without `https://`) gets a `308` redirect to
  the same URL in https (the `Host` header is only copied when it is a plain host[:port]).
- The ports of a host share their cookies, and a browser refuses to replace a `Secure` cookie over
  http. Each scheme has its own session cookie: `tdsp_session`, and `__Host-tdsp_session`
  (`Secure`) over HTTPS. Behind a reverse proxy on the same machine, `X-Forwarded-Proto` tells the
  scheme.
- A DSP's code (`#CODE` in `--dsp`, better in `TDSP_DSP`: not in `ps`) is kept in memory only,
  never sent to a client, logged or shown (`DspSpec` hides it from its repr). Read-only sessions
  cannot enter one; a refused code costs 2 s.
- A full session can make the server connect to an address of its choice (`device.add`): any
  host and port the server reaches. Only a host name or an IP address is accepted, and a DSP on
  USB only by its number: `usb:PATH`, which opens and writes to the file named, is for the
  command line. Read-only sessions cannot add or remove a DSP.
- Device safety: no store to preset F00, no test-tone generator (`0x39`), no device-PIN setter
  (`0x2f`): this app gives a locked DSP its code, it never sets or changes one.

## 9. Command line

Every option also reads `TDSP_<NAME>` from the environment (the simulator: `TDSP_SIM_<NAME>`;
`envvars.py`).

```
tracks-dsp-controller [serve] --dsp 192.168.1.50 [options]   # "serve" is the default sub-command
  --dsp [NAME=][MODEL@]HOST[:PORT][/ID][#CODE]   (repeatable; HOST demo: simulated
                            in-process; HOST usb, usb:N, usb:PATH: a DSP on USB; #CODE: the
                            code of a locked DSP; without --dsp: no DSP, clients add them)
  --host 0.0.0.0           --port 8080
  --pin 0000               --view-pin CODE|off   (read-only access; default: generated)
  --meter-rate 5           (1–10 Hz)
  --resync-interval 0      (seconds, 0 = off)
  --command-timeout 0.5    --experimental        --profile file.toml
  --model auto              (default of every --dsp; auto: detected; or 408, 206, 204)
  --device-id N             (default of every --dsp: front-panel ID, 1–250; default: searched for)
  --demo-scenario demo      (of the demo DSPs: demo|silent|clipping|stress)
  --https                   (HTTPS too)          --https-port 8083   (differs from --port)
  --https-cert cert.pem --https-key key.pem
                            (else self-signed: [--https-names IP,name] [--https-dir DIR])
  --log-level info
tracks-dsp-controller usb                                     # the DSPs on USB (usb:N)
tracks-dsp-controller probe --dsp IP|usb {info|meters|dump-config|export-preset|diff-config|raw HEX}
tracks-dsp-controller proxy --listen 0.0.0.0:9761 --dsp IP --log frames.jsonl

tracks-dsp-controller sim [--model 408|206|204] [--host 0.0.0.0] [--port 9761] [--scenario demo]
                          [--state-dir DIR] [--preset SLOT=FILE(.bin|.prs)] [--fast] …
```

## 10. Design choices

| Choice | Why |
|---|---|
| FastAPI + uvicorn, asyncio | Native WebSocket support, Pydantic models, one process |
| Svelte 5 + TypeScript + Vite, built into the Python package | Server-driven Python UI frameworks round-trip every update through the server, which makes 5 Hz × 12 meters and smooth faders on phones harder. Svelte compiles to small vanilla JS. |
| Store updated after the DSP ACK | Every client converges on the device's real state |
| Coalescing per parameter key | Several people moving faders must not flood a one-request-at-a-time device |
| `--experimental` gate for unverified parameters | Ship verified features without risking wrong values on a live system |
| No database | Presets live in the DSP; nothing else needs to persist |
| Simulator first, protocol profile for uncertain details | Development and CI without a DSP; hardware verification only adjusts the profile |
| Standalone executables with PyInstaller (linux-amd64, linux-arm64, windows-amd64) | One downloadable file, no Python needed on the target machine |
| USB through hidraw on Linux, `hidapi` elsewhere | Linux (servers, Docker, Raspberry Pi) needs no native package and keeps `flock`; Windows and macOS have no hidraw, and `hidapi` ships wheels for them |
| Android app: the built UI in a WebView, plain Kotlin, APK in the releases | A browser cannot keep Android on a Wi-Fi network without internet, go full screen over `http://`, or trust a self-signed certificate for good. The same UI build serves both, and the bridge (`window.TdspAndroid`) is only used when present. No cross-platform framework, no Play Store, no iOS (an iPhone adds the web app to its home screen). |
