<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Vertical meter of the Live view: linear dBu scale over the range set in Settings (−40 to
  // +20 dBu by default), graduated every 10 dB, colour zones
  // (dimmed behind the level), peak hold, highest level since the last reset, and
  // markers at the compressor and limiter thresholds.
  // The level turns to the limiter's or the compressor's colour while it acts, red on clip.
  import {
    COMP_COLOR,
    LIMIT_COLOR,
    MAX_COLOR,
    METER_BACKGROUND_OPACITY,
    meterFill,
    meterGradient,
  } from "../lib/scale";
  import {
    meterRange,
    meterTicks,
    segmentGaps,
    segmentLevel,
    segmentZoneStart,
  } from "../lib/meterrange.svelte";
  import { peakHold } from "../lib/peakhold.svelte";

  interface Props {
    level: number | null; // dBu; null = no data
    clip: boolean;
    comp?: boolean;
    limit?: boolean;
    compThreshold?: number | null; // dBu
    limitThreshold?: number | null; // dBu
    max?: number | null; // dBu, the highest level since the last reset
  }

  let {
    level,
    clip,
    comp = false,
    limit = false,
    compThreshold = null,
    limitThreshold = null,
    max = null,
  }: Props = $props();

  const BOTTOM = $derived(meterRange.min);
  const TOP = $derived(meterRange.max);
  const TICKS = $derived(meterTicks(BOTTOM, TOP));
  const pos = $derived((db: number) => Math.min(1, Math.max(0, (db - BOTTOM) / (TOP - BOTTOM))));
  // Segmented (Settings): the level reaches the top of its segment, a zone starts on a segment.
  const STEP = $derived(meterRange.segment);
  const ZONES = $derived(
    meterGradient("to top", (db) => pos(segmentZoneStart(db, BOTTOM, STEP))),
  );
  const GAPS = $derived(segmentGaps("to top", BOTTOM, TOP, STEP));
  const shown = (db: number) => pos(segmentLevel(db, BOTTOM, STEP));

  const peak = peakHold(() => level);
  const peakPos = $derived(peak.db === null ? 0 : shown(peak.db));
  const maxPos = $derived(max === null ? 0 : shown(max));
  const fill = $derived(level === null ? 0 : shown(level));
</script>

<div class="meter" class:nodata={level === null}>
  <div class="scale" aria-hidden="true">
    {#each TICKS as db (db)}
      <span style:bottom={`${pos(db) * 100}%`}>{db > 0 ? `+${db}` : db}</span>
    {/each}
  </div>
  <div class="bar" role="meter" aria-label={t("meter.level_dbu")} aria-valuenow={level ?? BOTTOM}
    aria-valuemin={BOTTOM} aria-valuemax={TOP}>
    <div class="zones" style:background={ZONES} style:opacity={METER_BACKGROUND_OPACITY}></div>
    <div
      class="fill"
      class:clipping={clip}
      class:stepped={STEP > 0}
      style:background={clip ? undefined : meterFill(ZONES, limit, comp)}
      style:clip-path={`inset(${((1 - fill) * 100).toFixed(2)}% 0 0 0)`}
    ></div>
    {#if GAPS}<div class="gaps" style:background={GAPS}></div>{/if}
    {#each TICKS as db (db)}
      <div class="tick" class:zero={db === 0} style:bottom={`${pos(db) * 100}%`}></div>
    {/each}
    <!-- The server tells the maximum once per second: until then, the peak hold is ahead of it. -->
    {#if maxPos > peakPos}
      <div class="peak" style:--at={maxPos} style:background={MAX_COLOR}></div>
    {/if}
    {#if peakPos > 0}<div class="peak" style:--at={peakPos}></div>{/if}
  </div>
  <div class="marks" aria-hidden="true">
    {#if compThreshold !== null}
      <span
        class="mark"
        style:bottom={`${pos(compThreshold) * 100}%`}
        style:--c={COMP_COLOR}
        title={t("meter.comp_threshold", { db: compThreshold })}>C</span
      >
    {/if}
    {#if limitThreshold !== null}
      <span
        class="mark"
        style:bottom={`${pos(limitThreshold) * 100}%`}
        style:--c={LIMIT_COLOR}
        title={t("meter.limit_threshold", { db: limitThreshold })}>L</span
      >
    {/if}
  </div>
</div>

<style>
  .meter {
    display: grid;
    grid-template-columns: 24px 16px 14px;
    height: 100%;
    min-height: 160px;
  }
  .scale,
  .bar,
  .marks {
    position: relative;
  }
  .scale span {
    position: absolute;
    right: 3px;
    transform: translateY(50%);
    font-size: 0.6rem;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
  .bar {
    border-radius: 3px;
    background: #0b0c0f;
    overflow: hidden;
  }
  .zones,
  .fill,
  .gaps {
    position: absolute;
    inset: 0;
  }
  .fill {
    transition: clip-path 120ms linear;
  }
  /* Segmented: a segment lights or goes out at once, like an LED. */
  .fill.stepped {
    transition: none;
  }
  .fill.clipping {
    background: var(--danger);
  }
  .tick {
    position: absolute;
    left: 0;
    right: 0;
    height: 1px;
    background: rgba(0, 0, 0, 0.55);
  }
  .tick.zero {
    background: rgba(255, 255, 255, 0.5);
  }
  .peak {
    position: absolute;
    left: 0;
    right: 0;
    /* never above the bar, which would hide it */
    bottom: min(var(--at) * 100%, 100% - 2px);
    height: 2px;
    background: #fff;
  }
  .mark {
    position: absolute;
    left: 0;
    transform: translateY(50%);
    font-size: 0.6rem;
    font-weight: 800;
    line-height: 1;
    padding: 1px 2px;
    border-radius: 2px;
    background: var(--c);
    color: #000;
  }
  .mark::before {
    /* a line back across the bar, at the threshold */
    content: "";
    position: absolute;
    right: 100%;
    top: 50%;
    width: 16px;
    height: 2px;
    background: var(--c);
  }
  .nodata .bar {
    opacity: 0.4;
  }
  /* In a narrow Live strip (LiveStrip is the container, content box): no scale, the bar and
     the marks only. 114 px = this meter (54) + gap (6) + fader (54); the usual strip has 118. */
  @container (width < 114px) {
    .meter {
      grid-template-columns: 16px 14px;
    }
    .scale {
      display: none;
    }
  }
  /* Short screen (a phone in landscape): the meter follows the fader's height. */
  @media (max-height: 499px) {
    .meter {
      min-height: 0;
    }
  }
  /* Very narrow Live strip: thinner bar and marks. */
  @container (width < 70px) {
    .meter {
      grid-template-columns: 12px 10px;
    }
    .mark {
      padding: 1px;
      font-size: 0.5rem;
    }
  }
</style>
