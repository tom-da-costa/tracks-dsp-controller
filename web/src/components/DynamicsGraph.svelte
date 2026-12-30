<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Level in → level out (lib/dynamics) of an output's compressor or limiter, with the other of
  // the two behind it, dashed, or of an input's noise gate; or of both, `kind="both"`: as strong,
  // each threshold with its letter, on a scale that zooms in on them, with the output's present
  // level as a point on the curve. Read-only.
  import { Tween } from "svelte/motion";
  import { app } from "../lib/app.svelte";
  import {
    chainPoint,
    compressorCurve,
    DYN_TOP,
    type DynChain,
    dynBottom,
    dynZoom,
    GATE_BOTTOM,
    gateCurve,
    ratioSlope,
    zoomPos,
  } from "../lib/dynamics";
  import { inStrip } from "../lib/layout";
  import { COMP_COLOR, LIMIT_COLOR, toPos } from "../lib/scale";
  import { activeThresholds } from "../lib/summary";
  import type { Compressor, Gate, Limiter } from "../lib/types";

  /** `fill`: as tall as its parent (a flex column) allows, instead of a fixed height. */
  type Props = { fill?: boolean } & (
    | { kind: "compressor" | "limiter"; compressor: Compressor; limiter: Limiter }
    | { kind: "both"; compressor: Compressor; limiter: Limiter; signal: Signal }
    | { kind: "gate"; gate: Pick<Gate, "threshold_db"> }
  );
  /** From the output's meter: its level, measured after both, and which of them is at work. */
  interface Signal {
    level: number | null;
    comp: boolean | null;
    limit: boolean | null;
  }
  interface Stage {
    d: string;
    color: string;
    threshold: number;
    active: boolean;
  }

  const props: Props = $props();

  const strip = inStrip();
  const MIN_HEIGHT = strip ? 96 : 150;
  const PAD = { left: 24, right: 4, top: 4, bottom: 13 };

  let width = $state(140);
  let measured = $state(0);
  const HEIGHT = $derived(props.fill ? Math.max(MIN_HEIGHT, measured) : MIN_HEIGHT);
  const both = $derived(props.kind === "both");
  /** The output's compressor and limiter, `kind="both"`. */
  const chain = $derived.by((): DynChain | null => {
    if (props.kind !== "both") return null;
    const { compressor } = props;
    const on = activeThresholds(props);
    const slope = ratioSlope(app.hello?.profile.ratios[compressor.ratio]);
    return {
      comp: on.comp === null ? null : { threshold_db: on.comp, knee_db: compressor.knee_db, slope },
      limit: on.limit,
    };
  });
  const zoomed = $derived(chain && dynZoom(chain));
  /** Lowest level of both axes, highest input (right) and highest output (top). */
  const { bottom, right, top } = $derived.by(() => {
    if (zoomed) return zoomed;
    const low =
      props.kind === "gate"
        ? GATE_BOTTOM
        : dynBottom([props.compressor.threshold_db, props.limiter.threshold_db]);
    return { bottom: low, right: DYN_TOP, top: DYN_TOP };
  });
  const x = (db: number) =>
    PAD.left +
    Math.max(1, width - PAD.left - PAD.right) *
      (zoomed ? zoomPos(db, zoomed, right, zoomed.lowX) : toPos(db, bottom, right));
  const y = (db: number) =>
    PAD.top +
    (HEIGHT - PAD.top - PAD.bottom) *
      (1 - (zoomed ? zoomPos(db, zoomed, top, zoomed.lowY) : toPos(db, bottom, top)));
  const ticks = $derived.by(() => {
    const from = zoomed?.zoom ?? bottom;
    const step = right - from > 90 ? 40 : both && right - from <= 60 ? 10 : 20;
    const main = Array.from({ length: Math.floor((20 - from) / step) + 1 }, (_, i) => 20 - i * step);
    // Where the scale changes, and the middle of its tighter part.
    const low = zoomed && zoomed.zoom > bottom ? [zoomed.zoom, (zoomed.zoom + bottom) / 2] : [];
    return [...new Set([...main.filter((db) => db > from && db < right), ...low])];
  });

  /** Where the signal is: on the curve, or above it while the attack lets it through. */
  const signal = $derived.by(() => {
    if (props.kind !== "both" || !chain || props.signal.level === null) return null;
    const { level, comp, limit } = props.signal;
    return {
      ...chainPoint(chain, level, right),
      below: level < bottom,
      color: limit ? LIMIT_COLOR : comp ? COMP_COLOR : null,
    };
  });
  // Between two readings, as fast as the bars of the meters. Numbers, not the point: the same level
  // again moves nothing.
  const MOVE = { duration: 120, easing: (k: number) => k };
  const inTarget = $derived(Math.min(right, Math.max(bottom, signal?.in ?? bottom)));
  const outTarget = $derived(Math.min(top, Math.max(bottom, signal?.out ?? bottom)));
  const inNow = Tween.of(() => inTarget, MOVE);
  const outNow = Tween.of(() => outTarget, MOVE);

  const path = (points: [number, number][]) =>
    points.map(([i, o], n) => `${n ? "L" : "M"}${x(i).toFixed(1)},${y(o).toFixed(1)}`).join("");
  /** The curve of `kind`, then the one drawn behind it. */
  const [own, other] = $derived.by((): [Stage, Stage?] => {
    if (props.kind === "gate") {
      const threshold = props.gate.threshold_db;
      const d = path(gateCurve(threshold, bottom, right));
      return [{ d, color: "var(--accent)", threshold, active: true }];
    }
    const { kind, compressor, limiter } = props;
    const slope = ratioSlope(app.hello?.profile.ratios[compressor.ratio]);
    const comp: Stage = {
      d: path(compressorCurve(compressor, slope, bottom, right)),
      color: COMP_COLOR,
      threshold: compressor.threshold_db,
      active: chain ? chain.comp !== null : compressor.ratio > 0,
    };
    const limit: Stage = {
      d: path(
        compressorCurve({ threshold_db: limiter.threshold_db, knee_db: 0 }, 0, bottom, right),
      ),
      color: LIMIT_COLOR,
      threshold: limiter.threshold_db,
      active: !chain || chain.limit !== null,
    };
    return kind === "limiter" ? [limit, comp] : [comp, limit];
  });
</script>

<div class="graph" class:strip class:fill={props.fill} bind:clientWidth={width} bind:clientHeight={measured}>
  <svg {width} height={HEIGHT} role="img" aria-label={t("dyn.curve")}>
    <title>{t("dyn.curve")}</title>
    {#if zoomed}
      <!-- The part with the tighter scale. -->
      <rect class="low" x={PAD.left} y={PAD.top} width={x(zoomed.zoom) - PAD.left} height={HEIGHT - PAD.top - PAD.bottom} />
      <rect class="low" x={x(zoomed.zoom)} y={y(zoomed.zoom)} width={width - PAD.right - x(zoomed.zoom)} height={HEIGHT - PAD.bottom - y(zoomed.zoom)} />
    {/if}
    {#each ticks as db (db)}
      <line class="grid" class:zero={db === 0} x1={x(db)} x2={x(db)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
      {#if db < top}
        <line class="grid" class:zero={db === 0} x1={PAD.left} x2={width - PAD.right} y1={y(db)} y2={y(db)} />
        <text class="out" x={PAD.left - 3} y={y(db) + 3}>{db > 0 ? `+${db}` : db}</text>
      {/if}
      <text class="in" x={x(db)} y={HEIGHT - 3}>{db > 0 ? `+${db}` : db}</text>
    {/each}
    <!-- Unchanged level: out = in. -->
    <line class="unity" x1={x(bottom)} y1={y(bottom)} x2={x(top)} y2={y(top)} />
    {#if other?.active}<path class={both ? "own" : "other"} d={other.d} stroke={other.color} />{/if}
    {#if both && other?.active}
      <line class="threshold" stroke={other.color} x1={x(other.threshold)} x2={x(other.threshold)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
    {/if}
    {#if own.active}
      <line class="threshold" stroke={own.color} x1={x(own.threshold)} x2={x(own.threshold)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
    {/if}
    <!-- Off, over the limiter's curve, it would look as if nothing was limited. -->
    {#if own.active || !both || !other?.active}<path class="own" class:off={!own.active} d={own.d} stroke={own.color} />{/if}
    {#if both}
      <!-- On the bottom end of the threshold lines, one above the other: two close ones stay readable. -->
      {#each [own, other] as stage, i (i)}
        {#if stage?.active}
          <g class="letter" transform={`translate(${x(stage.threshold)} ${HEIGHT - PAD.bottom - 10 - 15 * i})`}>
            <rect x="-6" y="-6" width="12" height="12" rx="2" fill={stage.color} />
            <text y="3.5">{i ? "L" : "C"}</text>
          </g>
        {/if}
      {/each}
    {/if}
    {#if signal}
      <g class="signal" class:below={signal.below}>
        <!-- On a flat part, or above the curve: the input is somewhere along this line. -->
        {#if signal.open}
          <line class="along" stroke={signal.color ?? "#fff"} x1={x(inNow.current)} x2={x(right)} y1={y(outNow.current)} y2={y(outNow.current)} />
        {/if}
        {#if signal.color}
          <circle class="halo" cx={x(inNow.current)} cy={y(outNow.current)} r="10" fill={signal.color} />
        {/if}
        <circle class="point" cx={x(inNow.current)} cy={y(outNow.current)} r="5" />
      </g>
    {/if}
  </svg>
</div>

<style>
  .graph {
    max-width: 340px;
    margin: 0 auto 6px;
    overflow: hidden;
  }
  /* In a strip (lib/layout): its columns set the width, never the graph. */
  .graph.strip {
    flex: none;
    width: 0;
    min-width: 100%;
    margin-bottom: 0;
  }
  /* The drawing follows the box, never the reverse. */
  .graph.fill {
    flex: 1;
    position: relative;
    width: 100%;
    max-width: none;
    min-height: 150px;
  }
  .fill svg {
    position: absolute;
    inset: 0;
  }
  svg {
    display: block;
    border-radius: 6px;
    background: #0b0c0f;
  }
  .grid {
    stroke: rgba(255, 255, 255, 0.1);
  }
  .grid.zero {
    stroke: rgba(255, 255, 255, 0.3);
  }
  .unity {
    stroke: rgba(255, 255, 255, 0.3);
    stroke-dasharray: 2 3;
  }
  path {
    fill: none;
    stroke-linejoin: round;
  }
  .own {
    stroke-width: 2.5;
  }
  .own.off {
    stroke: var(--muted);
  }
  .other {
    stroke-width: 1.5;
    stroke-dasharray: 5 4;
    opacity: 0.7;
  }
  .threshold {
    opacity: 0.45;
  }
  .low {
    fill: rgba(255, 255, 255, 0.045);
  }
  .along {
    stroke-width: 10;
    opacity: 0.4;
  }
  .halo {
    opacity: 0.55;
  }
  .point {
    fill: #fff;
    stroke: #0b0c0f;
    stroke-width: 1.5;
  }
  /* Under the bottom of the scale. */
  .below {
    opacity: 0.45;
  }
  text {
    fill: var(--muted);
    font-size: 9px;
    font-variant-numeric: tabular-nums;
  }
  .letter text {
    fill: #000;
    font-size: 10px;
    font-weight: 800;
    text-anchor: middle;
  }
  .out {
    text-anchor: end;
  }
  .in {
    text-anchor: middle;
  }
  /* Short screen (a phone in landscape): the strips keep their height for the sliders. */
  @media (max-height: 499px) {
    .graph.strip {
      display: none;
    }
  }
</style>
