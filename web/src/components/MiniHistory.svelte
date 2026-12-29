<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // The level of one channel over the last minute, tiny, as wide as its Live strip: the scale and
  // the colours of the meters, without numbers (LevelHistory, on the channel page, has them).
  import { app } from "../lib/app.svelte";
  import { type HistoryPoint, levelHistory } from "../lib/history";
  import { historyChannels, zoneStops } from "../lib/levelplot";
  import { meterRange } from "../lib/meterrange.svelte";
  import { meterPos } from "../lib/scale";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
  }

  let { path }: Props = $props();

  const WINDOW_MS = 60_000;
  const COLUMNS = 60;
  // The graph's own coordinates, stretched to the strip's width.
  const W = 100;
  const H = 26;

  const channels = $derived(historyChannels(path));
  const curves = $derived.by(() => {
    void app.meters; // the history is not reactive: it grows with each meter frame
    const end = levelHistory.last ?? 0;
    const x = (at: number) => W * (1 - (end - at) / WINDOW_MS);
    const y = (db: number) => H * (1 - meterPos(db, meterRange.min, meterRange.max));
    return levelHistory.segments(channels, WINDOW_MS, COLUMNS).map((points: HistoryPoint[]) => {
      const line = points
        .map((p, i) => `${i ? "L" : "M"}${x(p.at).toFixed(1)},${y(p.level).toFixed(1)}`)
        .join("");
      const [first, last] = [points[0]!, points[points.length - 1]!];
      return { line, area: `${line}L${x(last.at).toFixed(1)},${H}L${x(first.at).toFixed(1)},${H}Z` };
    });
  });
  const stops = $derived(zoneStops(meterRange.min, meterRange.max));
  const gradient = $derived(`mini-history-${path}`);
  const title = $derived(`${t("history.title")} (1 min)`);
</script>

<svg
  class:nodata={app.meters === null}
  viewBox={`0 0 ${W} ${H}`}
  preserveAspectRatio="none"
  role="img"
  aria-label={title}
>
  <title>{title}</title>
  <defs>
    <linearGradient id={gradient} gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="0" y2={H}>
      {#each stops as [offset, color], i (i)}<stop {offset} stop-color={color} />{/each}
    </linearGradient>
  </defs>
  {#each curves as { line, area }, i (i)}
    <path d={area} fill={`url(#${gradient})`} fill-opacity="0.3" />
    <path class="line" d={line} stroke={`url(#${gradient})`} />
  {/each}
</svg>

<style>
  svg {
    flex: none;
    display: block;
    width: 100%;
    height: 26px;
    border-radius: 4px;
    background: #0b0c0f;
  }
  .nodata {
    opacity: 0.4;
  }
  .line {
    fill: none;
    stroke-width: 1.2;
    stroke-linejoin: round;
    vector-effect: non-scaling-stroke;
  }
  /* Short screen (a phone in landscape): lower, then nothing, to leave the fader its travel (as
     LiveSummary). */
  @media (max-height: 499px) {
    svg {
      height: 14px;
    }
  }
  @media (max-height: 379px) {
    svg {
      display: none;
    }
  }
</style>
