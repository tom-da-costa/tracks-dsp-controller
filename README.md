# tracks-dsp-controller

Self-hosted web app to control a **t.racks DSP 408, 206 or 204** over the network from several
browsers at once (computers, tablets, phones), with live metering. The model is detected
automatically.

One backend process owns the TCP connection to the DSP. It serves a web UI, which also works on
phones, to every client on the local network and keeps them in sync in real time. It works fully
offline.

> [!WARNING]
> **Unofficial software.** This project is not affiliated with, endorsed by or supported by
> Thomann, t.racks or Musicrown. The DSP protocol was reverse-engineered; the official editor
> remains the reference.
>
> **Vibe-coded.** Most of the code and documentation was written by an AI coding assistant
> (Claude Code), directed, reviewed and tested by a human on a real DSP 408. It is tested
> (unit, end-to-end and against hardware), but it has not been audited line by line.
>
> A DSP drives amplifiers and speakers: a wrong value can be loud or damage equipment. Try it
> on the simulator or on a spare preset first, keep backups of your presets, and use it at your
> own risk. The software comes with **no warranty** ([AGPL-3.0](LICENSE), sections 15–16).

Try it without a DSP: `uv run tracks-dsp-controller --dsp demo`, then open http://localhost:8080
(code `0000`).

## Screenshots

Taken with a simulated DSP 408 (`--dsp demo`).

In a web browser on a computer:

| Live | Channel page |
| :---: | :---: |
| <img src="docs/screenshots/desktop-live.png" width="400" alt="Live view: settings summary, meters, faders and mute for the inputs and outputs"> | <img src="docs/screenshots/desktop-channel.png" width="400" alt="Channel page of Out 1: strip, frequency response, every setting and the level history on one screen"> |
| **All-in-one** | **Params: delay** |
| <img src="docs/screenshots/desktop-all-in-one.png" width="400" alt="All-in-one view: one column per channel with a tiny frequency curve, the routing and the compressor with its curve"> | <img src="docs/screenshots/desktop-delay.png" width="400" alt="Params view, delay: every channel on one time axis, in ms and metres"> |
| **Presets** | **Limiter calculator** |
| <img src="docs/screenshots/desktop-presets.png" width="400" alt="Presets: recall and store U01 to U20"> | <img src="docs/screenshots/desktop-limiter.png" width="400" alt="Limiter calculator: thresholds computed from the amplifier and speaker, applied to the selected outputs"> |

On a phone, in landscape:

| Live | Channel page |
| :---: | :---: |
| <img src="docs/screenshots/phone-live.png" width="400" alt="Live view on a phone: the 12 channels fitted to the screen, the channel picker in the 12/12 button"> | <img src="docs/screenshots/phone-channel.png" width="400" alt="Channel page on a phone: level meter and level history"> |

## Features

- **Every DSP parameter**: gain, mute, phase, 4 → 8 routing matrix, PEQ (8 bands on inputs, 9 on
  outputs), high/low-pass filters, delay (in ms or metres), compressor and limiter on outputs,
  noise gate and 31-band GEQ on inputs, channel names.
- **Channel links**: linked channels follow each other, as on the DSP. Optionally (Settings ›
  *Merge linked channels*), a link group shows as one channel ("Out 1+5") in every view except
  Link and Routing.
- **Channel colours**: one colour per channel, the same in every view; a link group takes the
  colour of its lowest-numbered channel.
- **Frequency response graph**: on each channel page (filters, PEQ, GEQ), with other channels'
  curves as overlays. Drag a PEQ band's marker for its frequency and gain, turn the mouse wheel
  over it for its Q.
- **Limiter calculator**: compressor and limiter thresholds from the amplifier gain and the
  speaker's power, impedance and load.
- **Presets**: recall, store and rename U01–U20, with an "unsaved changes" indicator.
- **Preset files**: export the live setup as a `.prs` file of the official t.racks editor, or
  import one (and store it in a slot); the outputs are muted while a file loads.
- **Backup of all presets**: U01–U20 in one file, to restore after a fault or on a replacement DSP,
  without recalling them: the sound does not change. DSP 408 and 206; not verified on a real DSP
  yet, so it needs `--experimental`.
- **Live meters**: level, peak hold, clip, limiter and compressor indicators on every channel, 1 to
  10 Hz (5 by default).
- **Peaks and clips**: what happened during the show, per channel: highest level, and for CLIP, the
  limiter and the compressor, how much of the time with sound each was on and the longest at a
  stretch (a compressor that flickers from one that stays on), over a sliding period (10 s to 1 h) and since the last reset. Counted by the server, so
  every client sees the same numbers and nothing is missed while a phone sleeps.
- **Several DSPs**: one server controls one DSP or several (one `--dsp` each, models mixed, e.g. a
  main system and a delay line); the DSP picker shows each one's status and preset and switches
  the browser tab to another. DSPs can also be added (and removed) from the picker while the
  server runs; it forgets those when it restarts. The server can also start without any DSP: the
  app then asks for one.
- **Several people at once**: every browser sees every change, the last writer wins.
- **Mute all**: a button held for half a second mutes every input of every DSP at once.
  Everyone sees who did it, and the inputs that were on before can be turned back on in one go.
- **DSPs locked with a code**: a DSP protected with a code (set in the t.racks editor) is
  unlocked with it, given at start-up (`--dsp HOST#CODE`) or typed in the app; the code is only
  kept in the server's memory. Not tested on a real DSP yet (it follows the 204 and the 4x4 Mini).
- **Lock screen**: this browser becomes read-only on its current view until the access code is
  typed, for a computer or phone left unattended; a reload stays locked.
- **Clean shutdown**: *Disconnect from DSP and shutdown* (Settings) frees the DSPs (each accepts
  one program at a time, e.g. before opening the t.racks editor) and stops the server; with
  Docker Compose the container then stays stopped.
- **Unstable networks**: a dead link is detected within ~12 s, browsers and the server reconnect
  by themselves, and the command timeout adapts to the DSP's round trip (a Wi-Fi bridge or a VPN
  is fine). A banner says which link is down, and the controls are disabled meanwhile, so no
  change is silently lost. If the DSP is lost while a preset file loads (the outputs are muted
  meanwhile), the app offers to put the previous settings back.
- **Front panel**: a preset recalled on the DSP itself shows up in the app within a second or two,
  and a change prepared for the previous one is refused. (Checked on the simulator, not yet on a
  DSP.) A single value changed there is only seen when the DSP is read again: *Re-read from
  device* in Settings, or `--resync-interval`.
- **Access code and HTTPS**: a shared code (`--pin`, default `0000`), and a view code
  (`--view-pin`, generated at start if not set, shown in Settings) for read-only access:
  everything is shown, nothing can be changed (a guest, a phone left at front of house). With
  `--https`, HTTPS too, on its own port (8083), with your certificate or a self-signed one.
- **Another server**: the login screen's *Server* field (the server that served the page by
  default) connects to another one, for a frontend embedded in an app or served elsewhere. That
  server needs an access code of its own: the default `0000` only works on its own page and in
  the Android app.
- **Five languages**: the whole UI and its help in English, French, German, Russian or Chinese,
  following the browser's language until one is picked (Settings, the login screen or the Help
  page); units and DSP terms (PEQ, HPF, dBu, U01) stay as they are.
- **Offline**: no database, no internet access, no external assets.
- **Simulator**: `tracks-dsp-controller sim` runs a simulated DSP 408, 206 or 204 on the network,
  to test without a device (presets kept across restarts, fault injection, live console).

## Compatibility

✅ supported and tested · 🟡 should work, not tested by this project · ❌ not supported

| DSP | |
|---|---|
| t.racks DSP 408, firmware V0104P | ✅ every parameter the app edits was verified on this device |
| t.racks DSP 408, other firmware | 🟡 |
| t.racks DSP 206, DSP 204 (V0104P) | 🟡 same commands as the 408, checked against captures of a real 206 and notes from a real 204 ([PROTOCOL.md §10](docs/PROTOCOL.md)) |
| Other t.racks / Musicrown models (DSP 4x4 Mini…) | ❌ other channel counts and config layouts |

The model is detected automatically. The DSP is reached over Ethernet (TCP port 9761) or over
USB, and accepts one program at a time: the app **or** the official editor. Reports on untested
devices are welcome.

| Link to the DSP | |
|---|---|
| Ethernet (TCP 9761) | ✅ |
| USB (HID, no driver) | 🟡 the same frames as Ethernet, from a project that uses it on a real DSP 204; not yet tested on a DSP 408 by this project ([USB](#usb)) |

| Server | |
|---|---|
| Linux x86-64 | ✅ executable, Docker image or `uv run` |
| Linux arm64, e.g. Raspberry Pi 3 / 4 / 5 with a 64-bit OS | 🟡 executable, Docker image or `uv run` |
| Windows 10 / 11 x64 | 🟡 executable (built in CI) |
| macOS | 🟡 `uv run` or Docker (no executable) |

The Linux executables need glibc ≥ 2.36 (Debian 12, Ubuntu 24.04, Raspberry Pi OS bookworm and
later). From source: Python ≥ 3.12 with [uv](https://docs.astral.sh/uv/), and Node 22 or Docker to
build the UI.
Browsers: current Safari (iOS), Chrome (Android), Firefox and Chrome (desktop), from 360 px wide.

## Usage

Pick one way to run the server, then open `http://<server-ip>:8080` from any device on the LAN
(the server prints its addresses when it starts) and enter the access code (`--pin`, default
`0000`: change it).

### Standalone executable (nothing to install)

Download the file for your system from the
[latest release](https://github.com/tom-da-costa/tracks-dsp-controller/releases/latest)
(linux-amd64, linux-arm64 for a Raspberry Pi 64-bit, windows-amd64), then run it with the DSP's
address. With the command line, for example for version v0.9.0:

```bash
# Linux (linux-arm64 on a Raspberry Pi)
VERSION=v0.9.0
curl -LO https://github.com/tom-da-costa/tracks-dsp-controller/releases/download/$VERSION/tracks-dsp-controller-$VERSION-linux-amd64
chmod +x tracks-dsp-controller-$VERSION-linux-amd64
./tracks-dsp-controller-$VERSION-linux-amd64 --dsp 192.168.1.50 --pin 1234

# Demo without a DSP (a simulated DSP runs inside the app)
./tracks-dsp-controller-$VERSION-linux-amd64 --dsp demo
```

```powershell
# Windows (PowerShell); Windows may ask to allow it on the network the first time
$VERSION = "v0.9.0"
Invoke-WebRequest -OutFile tracks-dsp-controller-$VERSION-windows-amd64.exe `
  https://github.com/tom-da-costa/tracks-dsp-controller/releases/download/$VERSION/tracks-dsp-controller-$VERSION-windows-amd64.exe
.\tracks-dsp-controller-$VERSION-windows-amd64.exe --dsp 192.168.1.50 --pin 1234
```

To check a download, get `SHA256SUMS` from the same release (from 0.18.0 on) and run
`sha256sum --ignore-missing -c SHA256SUMS` next to the file. On Windows, compare it with
`Get-FileHash FILE`. Before updating, read the [upgrade notes](docs/upgrade-notes.md).

On an Android phone or tablet, the app (`…-android.apk` in the same release) connects to the
server: type its address on the login screen.

The latest build of `main` is always available as the
[**main** pre-release](https://github.com/tom-da-costa/tracks-dsp-controller/releases/tag/main-latest),
with fixed file names (`tracks-dsp-controller-main-linux-amd64` …), rebuilt on every push.

### From a clone, with uv

You need [Node 22](https://nodejs.org/) to build the UI, and [uv](https://docs.astral.sh/uv/), which
installs the right Python by itself. Install uv with one command:

```bash
# Linux, macOS
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then:

```bash
git clone https://github.com/tom-da-costa/tracks-dsp-controller.git && cd tracks-dsp-controller
make web   # build the UI: once, then after each git pull (without Node, it uses Docker)
uv run tracks-dsp-controller --dsp 192.168.1.50 --pin 1234
uv run tracks-dsp-controller --dsp demo   # demo without a DSP
uv run tracks-dsp-controller              # no DSP yet: add a real or demo one in the app (forgotten on restart)
```

Without `make` (Windows), build the UI with `cd web`, `npm ci`, `npm run build`, then `cd ..`.

Each DSP is a `--dsp [NAME=][MODEL@]HOST[:PORT][/ID][#CODE]`, repeated for several. The name is the
DSP's label in the app (default `dsp`, then `dsp2`…); the model, port and front-panel ID are
optional (default: `--model`, i.e. detected; 9761; `--device-id`, i.e. searched for). `demo` in
place of the address runs a simulated DSP inside the app, `usb` a DSP on USB ([USB](#usb)).

For a DSP locked with a code (4 digits or letters A-Z), add `#CODE` at the end:
`--dsp main=206@192.168.1.51:9761/2#A1BA`, `--dsp usb#1234`. Without it, the app asks for the
code. Other users of the machine can read a command line: to keep the code out of it, use the
variable (`TDSP_DSP="main=192.168.1.50#1234 delay=192.168.1.51#A1BA"`).

```bash
uv run tracks-dsp-controller --dsp main=192.168.1.50 --dsp delay=192.168.1.51 --pin 1234
uv run tracks-dsp-controller --dsp main=demo --dsp delay=206@demo   # demo: a 408 and a 206
```

### Docker

```bash
docker run -d -p 8080:8080 -e TDSP_PIN=1234 ghcr.io/tom-da-costa/tracks-dsp-controller --dsp 192.168.1.50

# Or Docker Compose
cp .env.example .env   # set TDSP_DSP, TDSP_PIN …
docker compose up -d
```

### HTTPS

Off by default. With `--https` (`TDSP_HTTPS=true`), the web UI is served over HTTPS too, on its own
port: `https://<server-ip>:8083`. `--https-port` changes it; it must differ from `--port`. HTTP
stays on and does not redirect to HTTPS: over HTTP, the access code travels in clear on the
network.

Give your certificate with `--https-cert` and `--https-key`. Without them, a self-signed one is
generated at the first start: the browser warns about it and asks to accept it. In Docker, publish
the port (`-p 8083:8083`), give the host's address with `TDSP_HTTPS_NAMES`, and keep `/app/tls` in a
volume; `compose.yaml` has the port and the volume already.

### USB

A DSP plugged into the server's USB port needs no driver: give `--dsp usb` in place of its
address (the first DSP found on USB), `--dsp usb:2` for the second one, or `--dsp usb:PATH`.
`tracks-dsp-controller usb` lists the DSPs found on USB with the value to give. The model,
name and ID work as with an address: `--dsp main=206@usb`. Unplugging the cable is like a
network drop: the app reconnects when it is plugged in again.

```bash
uv run tracks-dsp-controller usb              # --dsp usb:1  /dev/hidraw3  (…)
uv run tracks-dsp-controller --dsp usb --pin 1234
```

- **Linux**: only root may open the DSP (`/dev/hidraw*`) until a udev rule lets your user do it.
  Create `/etc/udev/rules.d/60-tracks-dsp.rules` with
  `SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0168", ATTRS{idProduct}=="0821", MODE="0660", TAG+="uaccess"`,
  run `sudo udevadm control --reload`, then unplug and plug the DSP again. For a service user
  without a login session (a Raspberry Pi), use `MODE="0666"` or `GROUP="plugdev"`.
- **Docker** (Linux): pass the DSP's node to the container (`docker run --device /dev/hidraw3 …
  --dsp usb`, or `devices:` in `compose.yaml`). The container runs as an unprivileged user, so
  the node must be open to it: `MODE="0666"` in the udev rule, or `--group-add` with the node's
  group. The number of the node can change when the DSP is plugged in again: then start the
  container with the new one.
- **Windows, macOS**: nothing to set up (the `hidapi` package, bundled in the executable).

The official editor and the app cannot use the same DSP at the same time over USB either.

### Command-line options

`tracks-dsp-controller [options]` runs the web app (the `serve` command, the default). Most
options can also be set with an environment variable (used by Docker and `.env`); a command-line
option wins over its variable. The old `DSP408_*` names (read with a warning in 0.8) are no
longer read: rename them to `TDSP_*`. `--dsp` replaced `--dsp-host` / `TDSP_HOST`, `--dsp-port`
/ `TDSP_PORT` and `--demo` / `TDSP_DEMO` (`--dsp HOST:PORT`, `--dsp demo`), in the other
commands too.

| Option | Variable | Default | What it does |
|---|---|---|---|
| `--dsp [NAME=][MODEL@]HOST[:PORT][/ID][#CODE]` | `TDSP_DSP` | | A DSP to control; repeat it for several (in the variable, separate them with spaces). `HOST` is its address, `usb` (or `usb:N`, `usb:PATH`) for a DSP on USB, or `demo` for a DSP simulated inside the app; port 9761 by default. `#CODE`: the code of a DSP locked with one. Without `--dsp`, the server starts with no DSP: add them in the app |
| `--model auto\|408\|206\|204` | `TDSP_MODEL` | `auto` | Default model of every `--dsp`: `auto` detects it; a number enforces it (refused if the device differs) |
| `--device-id N` | `TDSP_DEVICE_ID` | searched for | Default ID number (set on the DSP's front panel, 1-250) of every `--dsp`; setting it skips the search |
| `--pin CODE` | `TDSP_PIN` | `0000` | Access code asked by the web UI. Change it: `0000` is refused to pages served elsewhere (another server, another site) |
| `--view-pin CODE` | `TDSP_VIEW_PIN` | generated | A second code, for read-only access: the server refuses every change from those sessions (writes, presets, settings). Unset: a random 6-digit code, new at each start, printed and shown in Settings; `off`: no read-only access |
| `--host IP` | `TDSP_LISTEN_HOST` | `0.0.0.0` | Address the web server listens on |
| `--port N` | `TDSP_LISTEN_PORT` | `8080` | Port of the web UI over HTTP |
| `--https` | `TDSP_HTTPS` | off | Serve the web UI over HTTPS too ([HTTPS](#https)) |
| `--https-port N` | `TDSP_HTTPS_PORT` | `8083` | With `--https`: its port, which must differ from `--port` |
| `--meter-rate HZ` | `TDSP_METER_RATE` | `5` | Meter refresh rate, 1-10 Hz (also in the app's Settings, per DSP) |
| `--resync-interval S` | `TDSP_RESYNC_INTERVAL` | `0` (off) | Re-read the whole DSP config every S seconds, to see the values changed on its front panel (a preset recalled there is noticed without it) |
| `--command-timeout S` | `TDSP_COMMAND_TIMEOUT` | `0.5` | Floor of the adaptive command timeout; it grows on a slow link |
| `--experimental` | `TDSP_EXPERIMENTAL` | off | Allow parameters not yet verified on a real DSP 408 (always allowed on a `demo` DSP) |
| `--demo-scenario NAME` | `TDSP_DEMO_SCENARIO` | `demo` | Presets and signals of the `demo` DSPs: `demo`, `silent`, `clipping`, `stress` |
| `--https-cert FILE`, `--https-key FILE` | `TDSP_HTTPS_CERT`, `TDSP_HTTPS_KEY` | self-signed | Your certificate and its key (PEM) for HTTPS |
| `--https-names NAMES` | `TDSP_HTTPS_NAMES` | | Extra names or addresses for the self-signed certificate, comma-separated |
| `--https-dir DIR` | `TDSP_HTTPS_DIR` | the user's data directory | Where the self-signed certificate is kept |
| `--log-level LEVEL` | `TDSP_LOG_LEVEL` | `info` | `debug`, `info`, `warning` or `error` |
| `--profile FILE` | `TDSP_PROFILE` | | Protocol profile (TOML) overriding the model's built-in one |
| `--version` | | | Print the version |

Other commands, for diagnostics (`tracks-dsp-controller <command> --help` for their options):

| Command | What it does |
|---|---|
| `usb` | List the DSPs connected over USB, with the `--dsp usb:N` of each |
| `probe --dsp IP ACTION` | Query a DSP without the web app (`--dsp usb` too): identity, meters, config dump, preset file export ([docs/PROBE.md](docs/PROBE.md)) |
| `proxy --dsp IP --listen HOST:PORT --log FILE` | Sit between the official editor and the DSP and log every frame ([docs/captures.md](docs/captures.md)) |

## Using the app

- **Live** view (first tab): per channel, its level over the last minute (with marks when CLIP, LIM or CMP lit), a summary of its settings (a tiny EQ + filter curve,
  the crossover as `80→200`, the delay, the compressor / limiter thresholds), CLIP / CMP / LIM indicators (with the percentage of the last minute each was on; the period is adjustable; outlined when CMP or LIM stayed on for more than two seconds at a stretch), a meter graduated every
  10 dB with the compressor (C) and limiter (L) thresholds (unless off: ratio 1:1 or threshold at +20 dBu), a white line at the peak of the last 3 s and a pink one at the highest level since the last reset, SIG under it
  (signal above a threshold set in Settings, −60 dBu by default), the gain fader with − / + and MUTE. The meters' range
  (−40 to +20 dBu by default) and LED-style segments (continuous by default) are set in
  Settings.
- **Params** view: one setting at a time, each in a sub-tab. Params in the tab bar unfolds or
  folds the list of its sub-tabs; the view changes once one is picked. **Link** (channel links, with each channel's name) and **Routing** cover the whole system
  at once; the routing is a patch bay: inputs on the left, outputs on the right, drag one onto the
  other to connect them; each output shows the inputs it receives. Above it, a matrix (inputs in rows,
  outputs in columns) sets the same routing one cell at a time; show
  both, or only the one you prefer. The others show the channels you pick: gain, filters, compressor,
  limiter and gate are shown as one strip per channel, with vertical faders; the delays as
  horizontal faders on one time axis that zooms (2 ms … 680 ms, or auto); EQ as one frequency
  response graph per channel, on which the bands are edited, with the settings of the band
  selected under it. The compressor, the limiter and
  the gate show their curve (level in → level out, with the compressor's knee), here and in the next two views.
- **Channels** view: every setting of one channel, with the path of its signal block by block (those
  that change it are lit; a tap goes to their settings), its frequency response and the history
  of its level (last 10 s, 1 min or 5 min) with lines at the compressor and limiter thresholds. On a
  computer or a large tablet in landscape it fits the screen without scrolling: the channel's strip
  at the left, the frequency response, and the settings under it, all at once or in tabs depending on
  the room.
- **All-in-one** view: one column per channel with the settings you pick, in the order a system
  is set up (name, link, routing, filters, compressor, limiter, gain, EQ, delay, then the
  inputs' gate and GEQ), with the level over the last minute and a tiny EQ + filter curve on top and MUTE under each meter.
- In Live, Params and All-in-one, a small button at the top right (`12/12`) opens a panel that
  picks the channels shown (all, inputs, outputs or any set), the width of the strips (Live,
  Params), the small graphs of the strips (level history, frequency response; Live) and the settings shown (All-in-one). The choices are remembered in the browser; Live
  and Params share theirs.
- **…** tab (*More*): **DJ light**, **Peaks** and **Limiter calc**, as sub-tabs that unfold like those of Params. DJ light is one indicator, *TOO LOUD*, that
  fills the screen, for whoever sets the volume. It lights in the compressor's colour when at least
  one output's compressor or limiter acts or a channel clips (and names them); otherwise it stays grey and says *VOLUME OK*. Its
  brightness is adjustable (per browser). Flashing now and then is fine; if it stays lit, turn the
  volume down. Peaks shows, for every channel, its highest level and how much of the time CLIP, CMP and LIM were on
  (of the time with sound), how many times each came on, and the longest at a stretch. A compressor that flickers is the sweet spot, just under
  the limit: it can be on most of the time, but never for more than two seconds at a stretch. The colour of a cell gets
  stronger with the time it stayed on for longer than that. Two periods are counted: a sliding one
  (1 minute by default, from 10 seconds to 1 hour; its length is set there or in Settings, for every client of the DSP) and since the last
  reset, per channel or for all of them. A switch picks the one shown; a tap on a channel unfolds both in full. The counters are those of one DSP, shared by every client, and in memory
  only: a restart of the server clears them and brings the period back to 1 minute.
- **Help** view (in the app's language): how to use the app (tabs, buttons, screen
  lock, presets, settings, channel choice) and what each audio setting does (gain, delay, filters, EQ, dynamics, routing,
  links).
- **Full screen:** the ⛶ button at the bottom of the tab bar (Android, desktop browsers, iPad).
  Safari on an iPhone has no full screen for pages: there the button explains how to add the
  app to the home screen.
- **Android app:** `tracks-dsp-controller-vX.Y.Z-android.apk` in each release. It contains the
  same UI, in full screen with the screen kept on, and asks at login which server to use. It
  reaches the server over Wi-Fi even when that network has no internet access (Chrome would go
  through mobile data). It also opens and saves preset files, and trusts a self-signed
  certificate once you accept it. Install the APK on the phone (allow *Install unknown apps*
  when asked). See [android/README.md](android/README.md).
- **Install on the home screen:** iPhone: Safari › Share › *Add to Home Screen*; it then opens
  full screen without the browser bars. Android: use the app above; Chrome installs web apps
  only over HTTPS with a trusted certificate.

## Testing without a DSP

`tracks-dsp-controller --dsp demo` runs a simulated DSP inside the app. To test the whole network
path, `tracks-dsp-controller sim` runs, as a second process, a simulated DSP on TCP port 9761,
with fault injection and a console: see [docs/SIMULATOR.md](docs/SIMULATOR.md).

## Documentation

| Document | Content |
|---|---|
| [docs/SIMULATOR.md](docs/SIMULATOR.md) | The simulated DSP (`tracks-dsp-controller sim`): options, console, fidelity |
| [docs/PROBE.md](docs/PROBE.md) | `tracks-dsp-controller probe`: query a DSP from the command line |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup, checks, code rules, device safety |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, state model, command pipeline, simulator, client/server API, security |
| [docs/PROTOCOL.md](docs/PROTOCOL.md) | The DSP 408 network protocol, with a confidence level for each item and the open questions |
| [docs/captures.md](docs/captures.md) | How to capture protocol traffic (editor, proxy, probe) |
| [docs/release.md](docs/release.md) | Distribution and releases |

## Tech stack

Python ≥ 3.12 with uv, FastAPI and asyncio for the backend; Svelte 5, TypeScript and Vite for the
UI, built and embedded in the Python package; pytest, ruff and mypy for quality checks; CI on
GitHub Actions.

## Sources and credits

The protocol knowledge builds on the reverse-engineering work of these projects (GPL-3.0, and MIT
for BetterDSPControl and t.racks-studio). [docs/PROTOCOL.md §0](docs/PROTOCOL.md) says how much each one is trusted.

| Project | Device | Transport | Used for |
|---|---|---|---|
| [Aeternitaas/dsp-408-ui](https://github.com/Aeternitaas/dsp-408-ui) | DSP 408 | TCP 9761 | The only prior source tested on a DSP 408 (Flutter app): framing, gain, mute, matrix, GEQ, presets, meter poll |
| [juli303/t-dsp-ui](https://github.com/juli303/t-dsp-ui) | DSP 408 | TCP 9761 | Identical fork of dsp-408-ui |
| [FlexiFlizz/t.racks-DSP-control](https://github.com/FlexiFlizz/t.racks-DSP-control) | DSP 206 | TCP + USB HID | Python driver: delay, phase, dynamics, slopes; its Wireshark captures of a real 206 define the simulated 206 |
| [Givou/BetterDSPControl](https://git.thiemoo.at/Givou/BetterDSPControl) (MIT) | DSP 204, DSP 408 | TCP + USB HID | A control app tested on a real DSP 204: its protocol notes define the simulated 204, its USB notes the USB link |
| [IMBArator/miniDSP-Linux](https://github.com/IMBArator/miniDSP-Linux) | DSP 4x4 Mini | USB HID | The most rigorous documentation of the protocol family: framing, ACKs, presets, link, meter tail; USB HID reports and the hidraw lock |
| [clabeuhtegrite/t.racks-studio](https://github.com/clabeuhtegrite/t.racks-studio) (MIT) | DSP 206, DSP 408 | emulated firmware | Its measurements of where the DSP keeps the stored presets, and how to read and write them, make the backup possible (no code was copied) |

The summary at the top of the Live strips, the level history and the delays on one time axis are
inspired by the interfaces of [FlogFr/meredsp206](https://github.com/FlogFr/meredsp206) and
[lnx1-1/openTracksDSP](https://github.com/lnx1-1/openTracksDSP) (ideas only; no code was copied).

The **Limiter calc** page (… › Limiter calc, `web/src/lib/limiter.ts`) implements the method of **Marc.O**'s
"Intelligent limiter threshold" calculator ([hornplans.free.fr/limiteur.html](http://hornplans.free.fr/limiteur.html)),
dBu mode: formulas and constants (open load AES / 1.5625, closed AES / 2.34375, amplifier at
half power, 0.775 V = 0 dBu). It is re-implemented from the published formulas; no code was
copied.

GPL-3.0 code may be combined with this AGPL-3.0 project (GPLv3 §13 / AGPLv3 §13); MIT material keeps
its copyright notice.

## License

[GNU AGPL-3.0](LICENSE). t.racks is a brand of Thomann; the names are used only to describe
compatibility.
