<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Level in → level out (lib/dynamics) of an output's compressor or limiter, with the other of
  // the two behind it, dashed, or of an input's noise gate; or of both, `kind="both"`: as strong,
  // each threshold with its letter, on a scale that starts just under the first of them. Read-only.
  import { app } from "../lib/app.svelte";
  import { compressorCurve, DYN_TOP, dynBottom, dynZoomBottom, GATE_BOTTOM, gateCurve, ratioSlope } from "../lib/dynamics";
  import { inStrip } from "../lib/layout";
  import { COMP_COLOR, LIMIT_COLOR, toPos } from "../lib/scale";
  import { activeThresholds } from "../lib/summary";
  import type { Compressor, Gate, Limiter } from "../lib/types";

  /** `fill`: as tall as its parent (a flex column) allows, instead of a fixed height. */
  type Props = { fill?: boolean } & (
    | { kind: "compressor" | "limiter" | "both"; compressor: Compressor; limiter: Limiter }
    | { kind: "gate"; gate: Pick<Gate, "threshold_db"> }
  );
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
  const bottom = $derived.by(() => {
    if (props.kind === "gate") return GATE_BOTTOM;
    const { compressor, limiter } = props;
    if (props.kind !== "both") return dynBottom([compressor.threshold_db, limiter.threshold_db]);
    const on = activeThresholds(props);
    return dynZoomBottom([
      ...(on.comp === null ? [] : [on.comp - compressor.knee_db / 2]),
      ...(on.limit === null ? [] : [on.limit]),
    ]);
  });
  const x = (db: number) =>
    PAD.left + Math.max(1, width - PAD.left - PAD.right) * toPos(db, bottom, DYN_TOP);
  const y = (db: number) =>
    PAD.top + (HEIGHT - PAD.top - PAD.bottom) * (1 - toPos(db, bottom, DYN_TOP));
  const ticks = $derived.by(() => {
    const step = DYN_TOP - bottom > 90 ? 40 : both && DYN_TOP - bottom <= 60 ? 10 : 20;
    return Array.from({ length: Math.floor((20 - bottom) / step) + 1 }, (_, i) => 20 - i * step).filter(
      (db) => db > bottom,
    );
  });

  const path = (points: [number, number][]) =>
    points.map(([i, o], n) => `${n ? "L" : "M"}${x(i).toFixed(1)},${y(o).toFixed(1)}`).join("");
  /** The curve of `kind`, then the one drawn behind it. */
  const [own, other] = $derived.by((): [Stage, Stage?] => {
    if (props.kind === "gate") {
      const threshold = props.gate.threshold_db;
      const d = path(gateCurve(threshold, bottom, DYN_TOP));
      return [{ d, color: "var(--accent)", threshold, active: true }];
    }
    const { kind, compressor, limiter } = props;
    const slope = ratioSlope(app.hello?.profile.ratios[compressor.ratio]);
    const comp: Stage = {
      d: path(compressorCurve(compressor, slope, bottom, DYN_TOP)),
      color: COMP_COLOR,
      threshold: compressor.threshold_db,
      active: compressor.ratio > 0,
    };
    const limit: Stage = {
      d: path(
        compressorCurve({ threshold_db: limiter.threshold_db, knee_db: 0 }, 0, bottom, DYN_TOP),
      ),
      color: LIMIT_COLOR,
      threshold: limiter.threshold_db,
      active: true,
    };
    return kind === "limiter" ? [limit, comp] : [comp, limit];
  });
</script>

<div class="graph" class:strip class:fill={props.fill} bind:clientWidth={width} bind:clientHeight={measured}>
  <svg {width} height={HEIGHT} role="img" aria-label={t("dyn.curve")}>
    <title>{t("dyn.curve")}</title>
    {#each ticks as db (db)}
      <line class="grid" class:zero={db === 0} x1={PAD.left} x2={width - PAD.right} y1={y(db)} y2={y(db)} />
      <line class="grid" class:zero={db === 0} x1={x(db)} x2={x(db)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
      <text class="out" x={PAD.left - 3} y={y(db) + 3}>{db > 0 ? `+${db}` : db}</text>
      <text class="in" x={x(db)} y={HEIGHT - 3}>{db > 0 ? `+${db}` : db}</text>
    {/each}
    <!-- Unchanged level: out = in. -->
    <line class="unity" x1={x(bottom)} y1={y(bottom)} x2={x(DYN_TOP)} y2={y(DYN_TOP)} />
    {#if other?.active}<path class={both ? "own" : "other"} d={other.d} stroke={other.color} />{/if}
    {#if both && other?.active}
      <line class="threshold" stroke={other.color} x1={x(other.threshold)} x2={x(other.threshold)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
    {/if}
    {#if own.active}
      <line class="threshold" stroke={own.color} x1={x(own.threshold)} x2={x(own.threshold)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
    {/if}
    <!-- Off, over the limiter's curve, it would look as if nothing was limited. -->
    {#if own.active || !both}<path class="own" class:off={!own.active} d={own.d} stroke={own.color} />{/if}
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
