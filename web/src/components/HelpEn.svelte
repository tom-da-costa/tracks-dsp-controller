<script lang="ts">
  // English user guide, shown by Help.svelte (which holds the styles).
</script>

<section id="help-start">
  <h2>Getting started</h2>
  <p>
    This app controls one t.racks DSP (408, 206 or 204) over the network. Every phone, tablet
    or computer on the same network can open it at the same time, with the access code. All
    of them see the same settings and the live meters.
  </p>
  <ul>
    <li>
      <strong>Changes are live:</strong> moving a control changes the sound at once. Nothing
      needs to be "sent".
    </li>
    <li>
      <strong>Settings live in the DSP.</strong> To keep a setup after the DSP is switched off
      or another preset is recalled, store it in a preset (see <em>Presets</em>).
    </li>
    <li>No internet connection is needed.</li>
    <li>
      <strong>Server:</strong> the login screen connects to the server that served this page. To control another one (an app, or another computer running the server), type its address there, e.g. <code>192.168.1.20:8080</code>; the servers used before are suggested.
    </li>
    <li>
      <strong>DSP locked with a code:</strong> if a code was set on the DSP (in the t.racks editor), a <em>DSP</em> banner asks for it. Type its 4 characters (digits or letters) and tap <em>Unlock</em>. The server keeps it until it restarts; it can also be given at start-up (<code>--dsp HOST#CODE</code>). A read-only access cannot enter it.
    </li>
  </ul>
</section>

<section id="help-rail">
  <h2>The side bar</h2>
  <p>The bar on the left is the same in every view. From top to bottom:</p>
  <dl>
    <dt>»</dt>
    <dd>Unfolds the bar to show the names of the tabs; tap again to fold it.</dd>
    <dt>DSP (dot, name and model)</dt>
    <dd>
      The DSP this tab controls. The dot is green when it is online, red when the DSP or the server cannot be reached: a banner at the top then says which one (<em>SERVER</em> or <em>DSP</em>). The values shown are the last known and the controls are disabled until the link comes back, by itself (<em>Retry now</em> tries at once). <em>DEMO</em> means the DSP is simulated by the server (no device). Tap it for the list of the server's DSPs (a main system and a delay line, say): their status, preset and unsaved changes; tap one to switch to it. Each browser tab can show a different DSP. <em>Add a DSP</em>, at the bottom of the list, connects the server to one more, real or simulated (<em>Demo</em>); ✕ removes it. The server forgets the DSPs added this way when it restarts; those given at start-up (<code>--dsp</code>) stay and cannot be removed here. While the server has no DSP (started without <code>--dsp</code>, or the last one was removed), the app shows the form to add one.
    </dd>
    <dt>Preset</dt>
    <dd>
      The preset currently in the DSP (U01…U20, or F00). A small orange dot means <em>unsaved
      changes</em>: the settings differ from the stored preset. Tap it to open <em>Presets</em>.
    </dd>
    <dt>The tabs</dt>
    <dd>One icon per view (see <em>The tabs</em>).</dd>
    <dt>👤 Your name</dt>
    <dd>The name you gave at login, as the others see it. Tap it to open <em>Settings</em>.</dd>
    <dt>🔒 Lock screen</dt>
    <dd>Makes this device read-only until the access code is typed.</dd>
    <dt>🔇 Mute all</dt>
    <dd>
      Hold it for half a second (a bar fills it up) to mute every input of every DSP at once,
      ahead of any change waiting to be sent. Anyone with full access can, but not from a locked
      screen. A DSP that is offline is muted as soon as it is back. A banner then tells everyone
      who did it; <em>Turn them back on</em> only touches the inputs that were on before. The input meters
      still show what comes in. Nothing is blocked meanwhile: turning an input back on by hand,
      or recalling a preset, brings its sound back.
    </dd>
    <dt>⛶ Full screen</dt>
    <dd>Hides the browser's bars (phones and computers that allow it). An iPhone does not: add the app to the home screen (Safari › Share › Add to Home Screen) and open it from its icon.</dd>
  </dl>
</section>

<section id="help-tabs">
  <h2>The tabs</h2>
  <dl>
    <dt>🎛 Live</dt>
    <dd>
      For running a show: one strip per channel. Under its name, the level over the last minute, in small, with coloured marks on top when CLIP, LIM or CMP lit, then a tiny frequency curve (EQ and filters), the crossover (<em>XO</em>, e.g. 80→200: from 80 to 200 Hz), the delay, and the
      compressor / limiter thresholds in dBu (<em>CMP/LIM</em>; "—": the compressor is off). On a
      phone held sideways, only the two curves are shown. Below, big CLIP / CMP / LIM lights, a meter
      (with markers at the compressor <em>C</em> and limiter <em>L</em> thresholds and a white
      peak line, held 3 s, and a pink one at the highest level since the last reset; no marker for a compressor at 1:1 or a threshold at +20 dBu, which count as off), the gain fader and MUTE. Tap a channel's name to open its page.
      The percentage under CLIP, CMP and LIM is how much of the time with sound each was on lately (the last minute by default,
      see <em>More › Peaks</em>); CMP and LIM are outlined when they stayed on for more than two seconds
      at a stretch: without the outline, they only flickered, whatever the percentage. CLIP stays outlined in red once the channel clipped, until the next reset.
    </dd>
    <dt>🎚 Params</dt>
    <dd>
      One setting at a time. Tap <em>Params</em> to unfold its sub-tabs in the tab bar, or fold them
      back, then pick one (<em>More</em> works the same way). <em>Link</em> groups
      channels so that they move together, and renames them; <em>Routing</em> joins the inputs, on
      the left, to the outputs, on the right, with cables (see both below). The others show the
      channels you pick: Gain, Delay, EQ, Filters, Comp, Limit, Gate and GEQ. Most are shown as one strip per channel, side by side, to compare and
      adjust them together. Delay shows every channel on one time axis (see <em>Delay</em>). EQ
      shows one frequency graph per channel with its bands side by side: tap a band, or its dot on
      the graph, and the sliders below edit it.
    </dd>
    <dt>🔈 Channels</dt>
    <dd>
      Everything about one channel on one page: its meter with CLIP / CMP / LIM, the path of its
      signal (from its inputs for an output, up to its outputs for an input; a lit block changes
      the signal, a tap opens its setting in
      <em>Params</em>, and back returns to the channel), the history of
      its level (10 s, 1 min or 5 min, since this page was opened; the coloured marks on top
      show when CLIP, LIM or CMP lit, the lines <em>C</em> and <em>L</em> are the compressor and limiter thresholds), its frequency
      response graph (with other channels' curves on top if you pick them under
      <em>Compare with</em>), all its settings, and at the bottom its peaks and clips (see <em>More › Peaks</em>). Pick the channel in the row at the top.
      On a computer or a large tablet, every setting is on the screen at once, without scrolling:
      the page is reduced to fit, so a larger window shows it larger. Tap the channel's name (✎) to
      change it.
    </dd>
    <dt>▥ All-in-one</dt>
    <dd>
      One column per channel with the settings you pick with the button at the top right, in the order a system is
      set up: Name, Link, Routing, Filters, Comp, Limit, Gain, EQ, Delay, then Gate and GEQ (inputs
      only, hidden at first). The level over the last minute, with the same marks as in Live, and a tiny frequency curve (EQ and
      filters) head each column, and <strong>Mute</strong> sits under each meter. Handy on a computer to
      see a whole system.
    </dd>
    <dt>☰ Presets</dt>
    <dd>Recall and store the DSP's presets (see <em>Presets</em>).</dd>
    <dt>⚙ Settings</dt>
    <dd>Meter refresh rate, display options, who is connected, the device (see <em>Settings</em>).</dd>
    <dt>❓ Help</dt>
    <dd>This page.</dd>
    <dt>⋯ More › DJ light</dt>
    <dd>
      One big indicator, <em>TOO LOUD</em>, for whoever sets the volume. It lights when at least one output's
      compressor or limiter is acting or a channel clips, and says which; otherwise it shows <em>VOLUME OK</em>. Flashing now and then is fine; if it
      stays lit, turn the volume down. Its brightness is set at the bottom.
    </dd>
    <dt>⋯ More › Peaks</dt>
    <dd>
      What happened during the show, for every channel: its highest level, then for CLIP, CMP (compressor) and LIM
      (limiter) how much of the time it was on (counting only the time with sound), how many times it came on, and the longest at a stretch (<em>max</em>). A compressor that
      flickers is the sweet spot, just under the limit: it comes on often, and <em>max</em> stays under 2 seconds, even with a high
      percentage. When <em>max</em> is longer, it stayed on: the system was pushed too hard, and the cell gets stronger; <em>&gt; 2 s</em>, in
      the details, says for how much of the time. The limiter and CLIP should stay at 0. Two periods are
      counted: a sliding one (the last minute by default), whose length is set at the top of the page or in
      Settings, and since the last reset; the switch at the top picks the one shown. The server counts, so nothing is missed while a phone sleeps, and everyone
      sees the same numbers. Tap a channel to unfold both
      periods in full and reset it; <em>↺ All</em> resets every channel, for everyone. The page says who did it. A reset does not touch the sliding period. The numbers are lost when the server stops.
    </dd>
    <dt>⋯ More › Limiter calc</dt>
    <dd>
      Computes compressor and limiter thresholds that protect your speakers, from the amplifier
      gain, the speaker's power and impedance and the type of box, then applies them to the
      outputs you pick (see <em>Limiter</em> below). The threshold is rounded down to the DSP's
      0.5 dB step, or up if you choose (up to 0.5 dB above the computed value). It also suggests an attack for
      the compressor of each way (sub, kick, mid, high), which you can change.
    </dd>
  </dl>
</section>

<section id="help-channels">
  <h2>Choosing the channels shown</h2>
  <p>
    In Live, Params and All-in-one, a small button at the top right shows how many channels are
    displayed (e.g. 12/12). Tap it to choose them, tap beside the panel to close it:
    <strong>All</strong>,
    <strong>In</strong> (inputs only), <strong>Out</strong> (outputs only), then one button per
    channel (A–D for the inputs, 1–8 for the outputs, with their names). A lit button means the
    channel is shown; tap a channel to show or hide it.
  </p>
  <ul>
    <li>In All-in-one, the same panel also chooses the settings shown in the columns.</li>
    <li>
      In Live and in the strip views of Params, <strong>Width</strong> sets the width of the channels (as a
      percentage of their usual width), to see more of them at once;
      <strong>Fit screen</strong> shares the screen's width between the channels shown (and
      follows a rotation or another pick), ↺ goes back to the default. Remembered on this
      device.
    </li>
    <li>
      In Live, <strong>Level history</strong> and <strong>Frequency response</strong> show or
      hide the two small graphs under the channels' names. Remembered on this device.
    </li>
    <li>
      Live and Params share one choice (and one width), All-in-one has its own; remembered on
      this device.
    </li>
    <li>
      Each channel has its own colour, the same everywhere. Linked channels share the colour
      of their group.
    </li>
    <li>
      With <em>Merge linked channels</em> (Settings), a group of linked channels shows as one
      channel, e.g. "Out 1+5".
    </li>
    <li>The band labelled <em>IN | OUT</em> separates the inputs from the outputs.</li>
  </ul>
</section>

<section id="help-controls">
  <h2>Faders, fields and buttons</h2>
  <dl>
    <dt>Faders</dt>
    <dd>
      A fader only moves when the drag <strong>starts on its knob</strong>, so scrolling the
      page never moves one by accident. − and + move one step; hold them to repeat. Tap the
      value above a fader to type a number. The marks beside faders and sliders show the scale;
      where there is little room, there are fewer marks and numbers.
    </dd>
    <dt>Number fields</dt>
    <dd>
      − / + change the value by one step of the DSP (hold to repeat); the slider under them
      moves it quickly; tap the number to type it. Values are always rounded to what the DSP
      can store.
    </dd>
    <dt>On / Off buttons</dt>
    <dd>Lit (green) means on. MUTE and Bypass light up red when active.</dd>
    <dt>Sections</dt>
    <dd>Tap a section's title (with the › arrow) to fold or unfold it.</dd>
    <dt>EQ graph</dt>
    <dd>
      Each EQ band has a numbered dot on the frequency graph: drag it sideways for its
      frequency and up / down for its gain; with a mouse, turn the wheel over it to change its
      Q. Grey dots are bands that do nothing (off, or at 0 dB). The curve is computed from the
      settings, without the channel's gain, dynamics and delay; the DSP's exact one may differ slightly.
    </dd>
    <dt>Badges</dt>
    <dd>
      A setting marked as not verified has not been tested on a real DSP 408 yet; on a real
      DSP it can only be changed if the server was started with <code>--experimental</code>.
    </dd>
  </dl>
</section>

<section id="help-together">
  <h2>Several people at once</h2>
  <p>
    Everyone can change everything; the last change wins, and everyone sees it at
    once.
  </p>
  <dl>
    <dt>🔒 Lock screen</dt>
    <dd>
      Makes <strong>this</strong> device read-only, for a phone or a computer left unattended:
      everything stays visible (meters included) and the view stays where it is, but nothing
      can be changed or navigated. <em>Unlock screen</em> asks for the access code. A reload
      stays locked.
    </dd>
    <dt>👁 Read-only access</dt>
    <dd>
      Logging in with the view code opens a read-only access: everything is shown (levels, settings, presets), nothing can
      be changed, and the server refuses it whatever the screen shows. For a guest, or a phone
      left at front of house. The side bar shows <em>Read-only access</em>,
      and the client list marks these clients. To make changes, log out and log
      in with the access code. The view code is shown in Settings › Connected clients (to
      sessions logged in with the access code); unless the server sets it
      (<code>--view-pin</code>), it is a new random code at each start, and
      <code>--view-pin off</code> turns read-only access off.
    </dd>
  </dl>
</section>

<section id="help-presets">
  <h2>Presets</h2>
  <p>
    A preset is a complete setup (every setting of every channel) stored in the DSP itself.
    The DSP holds 20 of them (U01–U20) plus the factory default (F00).
  </p>
  <dl>
    <dt>Recall</dt>
    <dd>
      Loads a preset: <strong>every current setting is replaced</strong>. If the current setup
      has unsaved changes, they are lost (the app asks first). It takes a few seconds.
    </dd>
    <dt>Store</dt>
    <dd>
      Saves the current setup into a preset slot, with a name (14 plain characters at most). It
      overwrites what that slot held. F00 cannot be overwritten.
    </dd>
    <dt>Unsaved changes</dt>
    <dd>
      Shown by an orange dot in the side bar and "● unsaved changes" on this page, with a
      <em>Save to Uxx</em> button to store them into the current preset. The list below it
      shows what changed, one line per setting (stored value → live value), with <em>Undo</em>
      to bring a setting back, or <em>Undo all</em>; recalling a preset lists what will be
      lost. The server knows the stored preset once it has seen it recalled or stored: before
      that, the changes cannot be listed.
    </dd>
    <dt>Export / Import .prs</dt>
    <dd>
      Preset files of the official t.racks editor. <em>Export live setup</em> saves the current
      setup to a file. <em>Import .prs…</em> loads a file into the DSP (<strong>every current
      setting is replaced</strong>; the outputs are muted while it loads) and can store it in a slot
      at the same time. Matrix levels and the PEQ bypass are not carried by these files. If the
      DSP is lost while it loads, the outputs stay muted: a banner then offers to put the
      previous settings back (until the server is restarted).
    </dd>
    <dt>Back up all presets / Restore a backup</dt>
    <dd>
      <em>Back up all presets</em> saves every stored preset (U01–U20) to one file, without recalling
      them: the sound does not change. The slots never stored are left out. Changes that are not
      stored yet are not in it: store them first. <em>Restore a backup…</em> shows the presets of
      such a file; the ones you check overwrite those of the DSP, each in its own slot. The live setup
      does not change: recall a restored preset to hear it. The file is a ZIP of <em>.prs</em> files, so
      each preset also opens in the official editor. As in every <em>.prs</em> file, the PEQ bypass is
      not kept; the matrix levels are. On a real DSP, both need the server's <code>--experimental</code>
      option for now.
    </dd>
  </dl>
</section>

<section id="help-settings">
  <h2>Settings</h2>
  <dl>
    <dt>Meters · Refresh rate</dt>
    <dd>How often the meters update (1–10 times a second). It applies to every connected device.</dd>
    <dt>Meters · Sliding period</dt>
    <dd>
      How far back the sliding counters of the <em>Peaks</em> tab look, from 10 seconds to 1 hour (1 minute by default). The last hour is always kept, so a longer period shows the past at once. It applies to every connected device.
    </dd>
    <dt>Meters · Scale bottom / top</dt>
    <dd>
      The range every meter shows, −40 to +20 dBu by default (+20 dBu is the DSP's full scale).
      Levels, CLIP and the colours do not change. This device only.
    </dd>
    <dt>Meters · Segments</dt>
    <dd>
      Draws the meters as a continuous bar (the default) or as segments of 1, 2, 5 or 10 dB, like
      an LED meter: a segment lights when the level reaches it and takes the colour of its top.
      This device only.
    </dd>
    <dt>Display · Language</dt>
    <dd>
      The app's language (also on the login screen and at the top of this help). It follows the
      browser's until one is picked. Units and DSP terms (PEQ, HPF, dBu…) stay as they are. This
      device only.
    </dd>
    <dt>Display · Merge linked channels</dt>
    <dd>
      Shows each group of linked channels as one channel in every view (except Link
      and Routing). A change applies to the whole group; names and routing stay per channel.
      This device only.
    </dd>
    <dt>Display · Signal indicator (SIG)</dt>
    <dd>
      The level above which SIG lights (−60 dBu by default). An unconnected input reads about
      −86 dBu. This device only.
    </dd>
    <dt>Connected clients</dt>
    <dd>Everyone using the app right now.</dd>
    <dt>Device</dt>
    <dd>
      The DSP's status, model and firmware, and the app's version. <em>Refresh from device</em>
      re-reads every setting from the DSP: use it after changing one on its front panel, which the
      app does not see (it notices a preset recalled there by itself). <em>Disconnect from DSP and shutdown</em> stops the
      server cleanly: it lets go of the DSP (which accepts one program at a time, e.g. to use
      the t.racks editor), then stops the app for everyone. The DSP keeps its settings.
    </dd>
    <dt>This browser</dt>
    <dd><em>Log out</em> leaves the app on this device only; the server keeps running.</dd>
  </dl>
</section>

<section id="help-audio">
  <h2>Audio settings explained</h2>
  <p>
    Each <strong>input</strong> (A–D) is a signal coming in; each <strong>output</strong> (1–8)
    feeds an amplifier. The DSP processes the inputs, sends them to the outputs (routing), and
    processes each output again.
  </p>
  <dl>
    <dt>Levels and meters (dBu)</dt>
    <dd>
      Levels are in dBu. The meters go up to +20 dBu, the most the DSP can handle:
      <strong>CLIP</strong> lights when a signal reaches it and distorts. Colours: green up to
      0 dBu, yellow up to +6, orange up to +12, red above. The level turns orange when a
      compressor acts, dark orange when a limiter acts, red on clip.
      <strong>SIG</strong> lights while a channel carries signal (above −60 dBu, adjustable in
      Settings).
    </dd>
    <dt>Gain</dt>
    <dd>The channel's volume, in dB (−60 to +12). 0 dB leaves the level as it is.</dd>
    <dt>Mute</dt>
    <dd>Silences the channel (its settings are kept).</dd>
    <dt>Phase (Ø)</dt>
    <dd>
      Inverts the signal's polarity. Useful when two speakers (e.g. a sub and a top) cancel
      each other around their crossover: try it and keep whichever sounds fuller.
    </dd>
    <dt>Delay</dt>
    <dd>
      Holds the signal back, set in milliseconds or in metres (the distance sound travels in
      that time). Used to align speakers placed at different distances from the listeners, so
      that their sound arrives together. The − / + next to
      <em>Auto</em> zoom the slider: they set where it ends, from 2 ms (fine adjustment) to the
      DSP's maximum; <em>Auto</em> follows the delays set (10 ms at least). A delay beyond the slider's end (») is
      changed with its own − / + or by typing it.
    </dd>
    <dt>Filters (high-pass / low-pass)</dt>
    <dd>
      A <strong>high-pass</strong> filter removes what is below its frequency (e.g. lows sent
      to a small top speaker); a <strong>low-pass</strong> removes what is above it (e.g. highs
      sent to a sub). Together they split the sound between speakers (crossover). The slope
      says how steep the cut is (6 to 48 dB per octave) and its shape: BW (Butterworth), BL
      (Bessel) or LR (Linkwitz-Riley, the usual choice to join two speakers). <em>Off</em>
      disables the filter and keeps its slope for when it is turned back on.
    </dd>
    <dt>EQ (parametric equaliser)</dt>
    <dd>
      Up to 8 bands on the inputs, 9 on the outputs, each boosting or cutting a range of
      frequencies. A band has a <strong>type</strong> (Peak: a bell around its frequency; Low /
      High Shelf: everything below / above it; LP / HP: low-pass / high-pass; Allpass: changes
      the phase only), a <strong>frequency</strong>, a <strong>gain</strong> (+ boosts,
      − cuts) and a <strong>Q</strong> (the width: a high Q is narrow, a low Q is wide). Each
      band can be switched off, and <em>Bypass</em> disables the whole EQ.
    </dd>
    <dt>GEQ (graphic equaliser)</dt>
    <dd>On the inputs: 31 fixed bands, one per third of an octave, each with its own gain.</dd>
    <dt>Compressor</dt>
    <dd>
      On the outputs. Above its <strong>threshold</strong>, it turns the level down by its
      <strong>ratio</strong> (e.g. 1:4: 4 dB more in gives 1 dB more out; <em>Limit</em> is the
      strongest). <strong>Attack</strong> is how fast it reacts, <strong>release</strong> how
      fast it lets go, <strong>knee</strong> how gently it starts. CMP lights while it acts. The
      graph shows the level that comes out for each level that goes in (theoretical curve; the
      DSP's knee may differ slightly), with the limiter dashed.
      On the channel page of a large screen, one graph shows both, enlarged around the
      thresholds: <em>C</em> marks the compressor's, <em>L</em> the limiter's. In the lighter part, the
      level is unchanged and the scale is tighter. The white point is the signal, with a halo while the
      compressor or the limiter is at work. The DSP only measures the level after them: the level
      before is worked out from the curve. Where the curve is flat it cannot be known: the point stops
      at the corner. During the attack, the level can go over the curve: the
      point then leaves it, along the dashed line (level unchanged), and comes back as the level is reduced.
    </dd>
    <dt>Limiter</dt>
    <dd>
      On the outputs: a ceiling the output level does not go above, to protect amplifiers and
      speakers. LIM lights while it acts; if it stays lit, the system is pushed too hard. The
      <em>Limiter calc</em> tab computes a safe threshold for your speakers.
    </dd>
    <dt>Noise gate</dt>
    <dd>
      On the inputs: closes (silences) the channel while its level is below the threshold,
      e.g. to cut a microphone's background noise between phrases. Attack, hold and release
      set how fast it opens, how long it stays open, and how fast it closes. The graph shows
      the level that comes out for each level that goes in: nothing below the threshold, no
      change above (theoretical curve).
    </dd>
    <dt>Routing</dt>
    <dd>
      Which inputs feed each output. Drag an input (left) onto an output (right), or the other way
      round, to connect them; tapping one, then the other does the same. To disconnect, tap the
      cable, then ✕; with a mouse, a right or middle click on the cable is enough. The small boxes
      in an output are the inputs it receives. The matrix above the cables sets the same routing,
      with inputs in rows and outputs in columns: tap a cell to connect, again to disconnect. A
      change in one shows in the other; use whichever suits you. The switch at the top shows the
      cables, both, or the matrix (remembered in this browser).
    </dd>
    <dt>Link</dt>
    <dd>
      Linked channels move together: a change to one applies to all (gain, mute, EQ, filters,
      dynamics, delay…), except their names and routing. When channels are linked, the first
      one (the lowest number) is the master: its settings are copied to the others. Used for
      stereo pairs (e.g. left and right subs). Under the channels, <em>Channel names</em> lets you
      rename each one at the same time.
    </dd>
  </dl>
</section>

<section id="help-safety">
  <h2>Good habits</h2>
  <ul>
    <li>Store your setup in a preset once it sounds right; keep a spare preset to experiment on.</li>
    <li>Turn the volume down before big changes to filters, EQ or routing.</li>
    <li>Watch the DJ light tab or the LIM lights: a limiter that stays lit means turn it down.</li>
    <li>Lock the screen of a device you leave unattended.</li>
  </ul>
</section>
