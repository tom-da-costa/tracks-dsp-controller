<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Level of one channel over the last seconds or minutes (channel page): the scale and colours
  // of the meters, a line at the compressor (C) and limiter (L) thresholds unless they are off,
  // and on top when CLIP, LIM or CMP lit.
  import { app } from "../lib/app.svelte";
  import { HISTORY_WINDOWS_S, type HistoryPoint, levelHistory } from "../lib/history";
  import { historyChannels, zoneStops } from "../lib/levelplot";
  import { meterRange, meterTicks } from "../lib/meterrange.svelte";
  import {
    COMP_COLOR,
    formatDb,
    LIMIT_COLOR,
    meterPos,
  } from "../lib/scale";
  import { inDesk } from "../lib/layout";
  import { activeThresholds } from "../lib/summary";
  import ChipBar from "./ChipBar.svelte";
  import Section from "./Section.svelte";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
  }

  let { path }: Props = $props();

  const STORAGE_KEY = "dsp408.historyWindow";

  function load(): number {
    try {
      const saved = Number(localStorage.getItem(STORAGE_KEY));
      return HISTORY_WINDOWS_S.find((s) => s === saved) ?? 60;
    } catch {
      return 60;
    }
  }

  let seconds = $state(load());

  function pick(key: string) {
    seconds = Number(key);
    try {
      localStorage.setItem(STORAGE_KEY, key);
    } catch {
      // not persisted: fine
    }
  }

  const duration = (s: number) => (s < 60 ? `${s} s` : `${s / 60} min`);

  const output = $derived(
    path.startsWith("outputs.") ? app.device?.outputs[Number(path.split(".")[1])] : undefined,
  );
  const thresholds = $derived.by(() => {
    const { comp, limit } = activeThresholds(output);
    return [
      { db: comp, color: COMP_COLOR, letter: "C", title: "meter.comp_threshold" as const },
      { db: limit, color: LIMIT_COLOR, letter: "L", title: "meter.limit_threshold" as const },
    ].flatMap(({ db, ...rest }) =>
      db !== null && db >= meterRange.min && db <= meterRange.max ? [{ db, ...rest }] : [],
    );
  });

  let width = $state(600);
  const desk = inDesk();
  let measured = $state(110);
  const HEIGHT = $derived(desk ? Math.max(110, measured) : 110);
  const LABEL = 13; // width of a threshold's letter, right of the plot
  const PAD = $derived({ left: 30, right: 4 + LABEL * thresholds.length, top: 8, bottom: 16 });
  const plotWidth = $derived(Math.max(1, width - PAD.left - PAD.right));

  const x = (at: number, end: number) =>
    PAD.left + plotWidth * (1 - (end - at) / (seconds * 1000));
  const y = (db: number) =>
    PAD.top + (HEIGHT - PAD.top - PAD.bottom) * (1 - meterPos(db, meterRange.min, meterRange.max));
  const BASE = $derived(HEIGHT - PAD.bottom);
  const labelX = (i: number) => width - PAD.right + 2 + i * LABEL;

  const channels = $derived(historyChannels(path));

  const graph = $derived.by(() => {
    void app.meters; // the history is not reactive: it grows with each meter frame
    const end = levelHistory.last ?? 0;
    const segments = levelHistory.segments(channels, seconds * 1000, plotWidth / 2);
    const points = segments.flat();
    return {
      lines: segments.map((s) => curve(s, end)),
      areas: segments.map((s) => area(s, end)),
      clip: marks(points, "clip", end),
      limit: marks(points, "limit", end),
      comp: marks(points, "comp", end),
      max: points.length ? Math.max(...points.map((p) => p.level)) : null,
    };
  });

  function curve(points: HistoryPoint[], end: number): string {
    return points
      .map((p, i) => `${i ? "L" : "M"}${x(p.at, end).toFixed(1)},${y(p.level).toFixed(1)}`)
      .join("");
  }

  function area(points: HistoryPoint[], end: number): string {
    const [first, last] = [points[0]!, points[points.length - 1]!];
    return `${curve(points, end)}L${x(last.at, end).toFixed(1)},${BASE}L${x(first.at, end).toFixed(1)},${BASE}Z`;
  }

  function marks(points: HistoryPoint[], mark: HistoryPoint["mark"], end: number): string {
    return points
      .filter((p) => p.mark === mark)
      .map((p) => `M${(x(p.at, end) - 1.5).toFixed(1)},3h3`)
      .join("");
  }

  const stops = $derived(zoneStops(meterRange.min, meterRange.max));
  const gradient = $derived(`history-${path}`);
</script>

<Section id="history" title={t("history.title")}>
  {#snippet actions()}
    <div class="windows">
      <ChipBar
        items={HISTORY_WINDOWS_S.map((s) => ({ key: String(s), label: duration(s) }))}
        selected={String(seconds)}
        onselect={pick}
        label={t("history.window")}
      />
    </div>
  {/snippet}
  <div
    class="plot"
    class:desk
    class:nodata={app.meters === null}
    bind:clientWidth={width}
    bind:clientHeight={measured}
  >
    <svg {width} height={HEIGHT} role="img" aria-label={t("history.title")}>
      <defs>
        <linearGradient id={gradient} gradientUnits="userSpaceOnUse" x1="0" x2="0" y1={PAD.top} y2={BASE}>
          {#each stops as [offset, color], i (i)}<stop {offset} stop-color={color} />{/each}
        </linearGradient>
      </defs>
      {#each meterTicks(meterRange.min, meterRange.max, 20) as db (db)}
        <line class="grid" class:zero={db === 0} x1={PAD.left} x2={width - PAD.right} y1={y(db)} y2={y(db)} />
        <text class="db" x={PAD.left - 4} y={y(db) + 3}>{db > 0 ? `+${db}` : db}</text>
      {/each}
      {#each graph.areas as d, i (i)}<path {d} fill={`url(#${gradient})`} fill-opacity="0.3" />{/each}
      {#each graph.lines as d, i (i)}<path class="line" {d} stroke={`url(#${gradient})`} />{/each}
      {#each thresholds as { db, color, letter }, i (letter)}
        <line class="threshold" stroke={color} x1={PAD.left} x2={labelX(i)} y1={y(db)} y2={y(db)} />
      {/each}
      <!-- Over both lines, side by side: two close thresholds stay readable. -->
      {#each thresholds as { db, color, letter, title }, i (letter)}
        <g class="letter" transform={`translate(${labelX(i)} ${y(db)})`}>
          <title>{t(title, { db })}</title>
          <rect x="0" y="-6" width={LABEL - 2} height="12" rx="2" fill={color} />
          <text x={(LABEL - 2) / 2} y="3.5">{letter}</text>
        </g>
      {/each}
      <path class="mark" d={graph.comp} stroke={COMP_COLOR} />
      <path class="mark" d={graph.limit} stroke={LIMIT_COLOR} />
      <path class="mark" d={graph.clip} stroke="var(--danger)" />
      <text x={PAD.left} y={HEIGHT - 4}>−{duration(seconds)}</text>
      <text class="max" x={width - 4} y={HEIGHT - 4}
        >{t("history.max", { db: formatDb(graph.max) })}</text
      >
    </svg>
  </div>
</Section>

<style>
  .windows :global(.chips) {
    margin: 0;
    padding: 0;
  }
  .windows :global(.chips button) {
    min-height: 30px;
    padding: 0 10px;
    font-size: 0.8rem;
  }
  /* Phone: beside the title, in every language. */
  @media (max-width: 499px) {
    .windows :global(.chips) {
      gap: 3px;
    }
    .windows :global(.chips button) {
      padding: 0 5px;
      font-size: 0.75rem;
    }
  }
  .plot {
    width: 100%;
    overflow: hidden;
  }
  /* Large screen (ChannelDesk): as tall as its card allows. */
  .plot.desk {
    position: relative;
    height: 100%;
    min-height: 110px;
  }
  .desk svg {
    position: absolute;
  }
  .nodata {
    opacity: 0.4;
  }
  svg {
    display: block;
    background: #0b0c0f;
    border-radius: 6px;
  }
  .line {
    fill: none;
    stroke-width: 1.5;
    stroke-linejoin: round;
  }
  .mark {
    stroke-width: 5;
  }
  .grid {
    stroke: rgba(255, 255, 255, 0.1);
  }
  .grid.zero {
    stroke: rgba(255, 255, 255, 0.3);
  }
  .threshold {
    stroke-width: 2;
  }
  text {
    fill: var(--muted);
    font-size: 10px;
    font-variant-numeric: tabular-nums;
  }
  .letter text {
    fill: #000;
    font-weight: 800;
    text-anchor: middle;
  }
  text.db,
  text.max {
    text-anchor: end;
  }
</style>
