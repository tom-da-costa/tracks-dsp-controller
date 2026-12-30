<script lang="ts">
  import { i18n, t, tn } from "../lib/i18n/index.svelte";
  // One channel of the Live view: the history of its level (MiniHistory), a summary of its settings
  // (LiveSummary), CLIP / CMP / LIM indicators (with how much of the sliding period each was on), a graduated meter with the dynamics thresholds and
  // SIG (signal present) under it, the gain fader with − / +, and MUTE. With `page`, the strip of
  // the channel page: without what the page shows larger, and with the phase.
  import { app } from "../lib/app.svelte";
  import { formatPercent, formatTime, percentNumber, shortDuration, stayedOn, windowLabel } from "../lib/counters";
  import { links } from "../lib/links.svelte";
  import { COMP_COLOR, LIMIT_COLOR } from "../lib/scale";
  import { liveHistory, liveResponse } from "../lib/liveoptions.svelte";
  import { nav } from "../lib/nav.svelte";
  import { SIGNAL_COLOR, signalLit } from "../lib/signal.svelte";
  import { activeThresholds } from "../lib/summary";
  import type { Activity, InputChannel, OutputChannel } from "../lib/types";
  import BigMeter from "./BigMeter.svelte";
  import Fader from "./Fader.svelte";
  import LiveSummary from "./LiveSummary.svelte";
  import MiniHistory from "./MiniHistory.svelte";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
    page?: boolean;
  }

  let { path, page = false }: Props = $props();

  const CLIP_LATCH_MS = 2000;

  const isOutput = $derived(path.startsWith("outputs."));
  const index = $derived(Number(path.split(".")[1]));
  const input = $derived(
    isOutput ? undefined : (app.device?.inputs[index] as InputChannel | undefined),
  );
  const output = $derived(
    isOutput ? (app.device?.outputs[index] as OutputChannel | undefined) : undefined,
  );
  const channel = $derived(input ?? output);
  const thresholds = $derived(activeThresholds(output));
  // Merged over the link group when "Merge linked channels" is on.
  const meter = $derived(links.meter(path));
  const level = $derived(meter.level);
  const clipNow = $derived(meter.clip);
  const comp = $derived(meter.comp ?? false);
  const limit = $derived(meter.limit ?? false);

  const counters = $derived(links.counters(path));
  const clips = $derived(counters?.clip.count ?? 0);
  const recent = $derived(counters?.recent);

  /** "Limiter: 12 % (Sliding period: 5 min)" */
  function title(name: string, activity: Activity | null | undefined): string {
    if (!activity) return name;
    const period = t("peaks.window_of", { time: windowLabel(app.countersWindow) });
    if (!activity.count) return `${name}: ${formatPercent(activity)} (${period})`;
    const how = t(stayedOn(activity) ? "peaks.stayed" : "peaks.flickered", {
      n: activity.count,
      time: shortDuration(activity.longest_s),
    });
    return `${name}: ${formatPercent(activity)}, ${how} (${period})`;
  }
  /** Outlined: it stayed on lately, it did not just flicker. */
  const held = (activity: Activity | null | undefined) => !!activity && stayedOn(activity);

  // CLIP stays lit for 2 s so that a short overload is seen.
  let clipUntil = $state(0);
  let now = $state(0);
  $effect(() => {
    const t = performance.now(); // `now` is not read here (see signalLit)
    now = t;
    if (clipNow) clipUntil = t + CLIP_LATCH_MS;
  });
  $effect(() => {
    if (clipUntil <= now) return;
    const timer = setTimeout(() => (now = performance.now()), clipUntil - now + 10);
    return () => clearTimeout(timer);
  });
  const clip = $derived(clipNow || clipUntil > now);
  const sig = signalLit(() => level);
</script>

<!-- How much of the sliding period it was on. -->
{#snippet share(activity: Activity | null | undefined)}
  {#if activity}
    <span class="share">{percentNumber(activity)}<span class="unit">%</span></span>
  {/if}
{/snippet}

{#if channel}
  <section class="strip" class:muted={channel.mute} style:--ch={app.color(path)}>
    {#if !page}
    <button class="name" onclick={() => nav.open(path)} title={t("common.open_channel")}>
      <span class="slot">{links.slot(path)}{links.mark(path)}</span>
      <strong>{links.name(path)}</strong>
    </button>

    {#if liveHistory.shown}<MiniHistory {path} />{/if}
    <LiveSummary {channel} graph={liveResponse.shown} />
    {/if}

    <div class="leds">
      <span
        class="led"
        class:clipped={clips > 0}
        class:on={clip}
        style:--c="var(--danger)"
        title={title(t("meter.clip"), recent?.clip) +
          (counters && clips
            ? `\n${tn("meter.clips_since", clips, { time: formatTime(counters.since, i18n.html) })}`
            : "")}
        ><span class="full">CLIP</span><span class="short">CL</span>
        {@render share(recent?.clip)}</span
      >
      {#if output}
        <span class="led" class:held={held(recent?.comp)} class:on={comp} style:--c={COMP_COLOR} title={title(t("meter.compressor"), recent?.comp)}
          ><span class="full">CMP</span><span class="short">CP</span>{@render share(recent?.comp)}</span
        >
        <span class="led" class:held={held(recent?.limit)} class:on={limit} style:--c={LIMIT_COLOR} title={title(t("meter.limiter"), recent?.limit)}
          ><span class="full">LIM</span><span class="short">LM</span>{@render share(recent?.limit)}</span
        >
      {/if}
    </div>

    <div class="body">
      <div class="vu">
        <BigMeter
          {level}
          {clip}
          {comp}
          {limit}
          compThreshold={thresholds.comp}
          limitThreshold={thresholds.limit}
          max={counters?.peak_db}
        />
        <!-- Is anything coming in / going out? Level with the fader's −. -->
        <span class="led sig" class:on={sig.lit} style:--c={SIGNAL_COLOR} title={t("meter.signal")}>SIG</span>
      </div>
      <Fader
        value={channel.gain_db}
        label={links.name(path)}
        disabled={!app.editable("gain_db")}
        onchange={(db) => app.set(`${path}.gain_db`, db)}
      />
    </div>

    <button
      class="mute"
      class:on={channel.mute}
      disabled={!app.editable("mute")}
      aria-pressed={channel.mute}
      onclick={() => app.set(`${path}.mute`, !channel.mute)}>MUTE</button
    >
    {#if page}
      <button
        class="switch"
        class:on={channel.phase}
        disabled={!app.editable("phase")}
        aria-pressed={channel.phase}
        title={t("strip.phase_title")}
        onclick={() => app.set(`${path}.phase`, !channel.phase)}>{t("channel.phase")}</button
      >
    {/if}
  </section>
{/if}

<style>
  .strip {
    /* --strip-w: the width set on a phone (LiveView); the content narrows down to 60 px. */
    flex: 0 0 var(--strip-w, 132px);
    container-type: inline-size;
    display: flex;
    flex-direction: column;
    gap: 8px;
    /* 5 px at the usual width, down to 2 px for a narrow strip */
    padding: 7px clamp(2px, calc((var(--strip-w, 132px) - 92px) / 8), 5px);
    background: var(--panel);
    border: var(--box-line) solid var(--line);
    border-radius: var(--radius);
    min-height: 0;
  }
  .name {
    border: 2px solid var(--ch);
    color: var(--ch);
    display: grid;
    min-height: 40px;
    padding: 2px 4px;
    line-height: 1.15;
    min-width: 0;
  }
  .name span,
  .name strong {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .slot {
    font-size: 0.7rem;
    color: inherit;
  }
  .strip.muted {
    /* Muted: red diagonal hatching (the name keeps its channel colour, which can itself be
       red). */
    background-image: repeating-linear-gradient(
      -45deg,
      rgb(255 77 94 / 0.3) 0 4px, /* --danger at 30 % */
      transparent 4px 16px
    );
  }
  .leds {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: 1fr;
    gap: 4px;
  }
  .led {
    display: grid;
    place-items: center;
    align-content: center;
    line-height: 1;
    height: 30px;
    border-radius: 6px;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.02em;
    background: var(--panel-2);
    color: var(--muted);
    border: 1px solid var(--line);
  }
  /* It clipped since the last reset. */
  .led.clipped {
    border-color: var(--danger);
    color: var(--danger);
  }
  /* It stayed on for more than two seconds lately; without this outline, it only flickered. */
  .led.held {
    border-color: var(--c);
    color: var(--c);
  }
  .share {
    font-variant-numeric: tabular-nums;
    letter-spacing: 0;
  }
  .led.on {
    background: var(--c);
    border-color: var(--c);
    color: #000;
    box-shadow: 0 0 10px var(--c);
  }
  .body {
    /* No shrinking below the fader's own height: it would overflow under MUTE and hide −. */
    flex: 1;
    display: flex;
    justify-content: center;
    gap: 6px;
  }
  /* Usual width: nearer the meter, to leave room for the fader's numbers at its right. */
  @container (width >= 114px) {
    .body > :global(.fader) {
      margin: 0 5px 0 -5px;
    }
  }
  .vu {
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    gap: 8px;
  }
  /* As wide as one of an output's three indicators, centred on the meter's bar, and centred on
     the fader's − (Fader `.step`: 32 px high, 28 px on a short screen). */
  .sig {
    justify-self: end;
    width: 36px;
    margin: 0 4px 1px 0;
  }
  .mute {
    min-height: 52px;
    font-weight: 800;
    font-size: 0.95rem;
  }
  /* Narrow strip (content box under 114 px = meter 54 + gap 6 + fader 54; the usual 132 px
     strip has 118): smaller indicators, tighter meter and fader (BigMeter drops its scale). */
  @container (width < 114px) {
    .leds {
      gap: 2px;
    }
    .led {
      font-size: 0.6rem;
      letter-spacing: 0;
    }
    .body {
      gap: 2px;
    }
    .sig {
      width: 100%;
      margin-right: 0;
    }
  }
  .mute.on {
    background: var(--danger);
    border-color: var(--danger);
    color: #fff;
  }
  /* Short screen (a phone in landscape): tighter, so that MUTE stays on screen. */
  @media (max-height: 499px) {
    .strip {
      --history-height: 14px;
      gap: 4px;
      padding-block: 3px;
    }
    .name {
      flex: none; /* the fader shrinks first: the name stays readable */
      min-height: 0;
      padding: 1px 4px;
    }
    .led {
      height: 22px;
    }
    .vu {
      gap: 5px;
    }
    .sig {
      margin-bottom: 3px;
    }
    .mute {
      min-height: 36px;
    }
  }
  /* No room at all for the level history (as LiveSummary): the fader keeps its travel. */
  @media (max-height: 379px) {
    .strip {
      --history-display: none;
    }
  }
  /* Very narrow strip (content box under 70 px, ~60 to 84 px wide: "Fit screen"). */
  .short {
    display: none;
  }
  @container (width < 70px) {
    .led {
      overflow: hidden;
      font-size: 0.5rem;
      letter-spacing: 0;
    }
    .full,
    .unit {
      display: none;
    }
    .short {
      display: inline;
    }
    .mute {
      padding: 0;
      font-size: 0.85rem;
    }
    .leds {
      gap: 1px;
    }
  }
</style>
