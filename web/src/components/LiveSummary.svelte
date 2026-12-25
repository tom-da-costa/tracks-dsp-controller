<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Top of a Live strip: a tiny frequency response (EQ + filters), then the crossover, the delay
  // and the compressor / limiter thresholds. Read-only; computed from the channel's settings.
  import { app } from "../lib/app.svelte";
  import { channelResponse, frequencies } from "../lib/response";
  import { COMP_COLOR, formatHz, LIMIT_COLOR, toPos } from "../lib/scale";
  import { compThreshold, crossoverText, delayText, thresholdText } from "../lib/summary";
  import type { InputChannel, OutputChannel } from "../lib/types";

  interface Props {
    channel: InputChannel | OutputChannel;
  }

  let { channel }: Props = $props();

  // The graph's own coordinates, stretched to the strip's width.
  const W = 100;
  const H = 30;
  const TOP_DB = 15;
  const BOTTOM_DB = -24;
  const FREQS = frequencies(80);
  const y = (db: number) => H * (1 - toPos(db, BOTTOM_DB, TOP_DB));

  const profile = $derived(app.hello?.profile);
  const curve = $derived(
    profile
      ? channelResponse(channel, profile.peq_types, profile.slopes, FREQS)
          .total.map((db, i) => `${i ? "L" : "M"}${((i / (FREQS.length - 1)) * W).toFixed(1)},${y(db).toFixed(1)}`)
          .join("")
      : "",
  );

  const output = $derived("limiter" in channel ? channel : undefined);
  const xo = $derived(crossoverText(channel.crossover));
  const xoTitle = $derived.by(() => {
    const { hpf, lpf } = channel.crossover;
    const text = (on: boolean, hz: number) => (on ? `${formatHz(hz)} Hz` : t("common.off"));
    return `${t("xo.hpf")}: ${text(hpf.enabled, hpf.freq_hz)} · ${t("xo.lpf")}: ${text(lpf.enabled, lpf.freq_hz)}`;
  });
  const comp = $derived(output ? compThreshold(output.compressor) : null);
</script>

<div class="summary">
  <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={t("graph.aria")}>
    <line x1="0" x2={W} y1={y(0)} y2={y(0)} />
    <path d={curve} />
  </svg>
  <div class="row" title={xoTitle}>
    <span class="key">XO</span>
    <span class="val" class:none={xo === null}>{xo ?? "—"}</span>
  </div>
  <div class="row" title={`${t("param.delay")}: ${channel.delay_ms.toFixed(3)} ms`}>
    <span class="key">{t("param.delay")}</span>
    <span class="val" class:none={channel.delay_ms === 0}
      >{delayText(channel.delay_ms)}<span class="unit">&nbsp;ms</span></span
    >
  </div>
  <!-- An empty line on the inputs, so that the strips stay aligned. -->
  <div class="row" title={output ? t("strip.thresholds") : undefined}>
    {#if output}
      <span class="key">C/L</span>
      <span class="val"
        ><span style:color={comp === null ? "var(--muted)" : COMP_COLOR}
          >{comp === null ? "—" : thresholdText(comp)}</span
        >/<span class="lim" style:--lim={LIMIT_COLOR}>{thresholdText(output.limiter.threshold_db)}</span></span
      >
    {/if}
  </div>
</div>

<style>
  .summary {
    display: grid;
    gap: 1px;
    min-width: 0;
  }
  svg {
    display: block;
    width: 100%;
    height: 32px;
    margin-bottom: 2px;
    border-radius: 4px;
    background: #0b0c0f;
  }
  line {
    stroke: rgba(255, 255, 255, 0.25);
    vector-effect: non-scaling-stroke;
  }
  path {
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.5;
    stroke-linejoin: round;
    vector-effect: non-scaling-stroke;
  }
  .row {
    display: flex;
    justify-content: space-between;
    gap: 4px;
    min-width: 0;
    height: 14px;
    font-size: 0.7rem;
    line-height: 14px;
    white-space: nowrap;
  }
  .key {
    color: var(--muted);
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .val {
    flex: none;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .none {
    color: var(--muted);
    font-weight: 400;
  }
  /* The limiter's dark orange, lightened to stay readable as small text. */
  .lim {
    color: color-mix(in srgb, var(--lim) 75%, #fff);
  }
  /* Narrow strip (LiveStrip is the container): the values alone, centred. */
  @container (width < 100px) {
    .row {
      justify-content: center;
    }
    .key {
      display: none;
    }
  }
  @container (width < 70px) {
    .row {
      font-size: 0.6rem;
    }
    .unit {
      display: none;
    }
  }
  /* Short screen (a phone in landscape): the graph alone, to leave the fader its travel, and
     nothing at all on the shortest ones. */
  @media (max-height: 499px) {
    .row {
      display: none;
    }
    svg {
      height: 18px;
      margin: 0;
    }
  }
  @media (max-height: 379px) {
    .summary {
      display: none;
    }
  }
</style>
