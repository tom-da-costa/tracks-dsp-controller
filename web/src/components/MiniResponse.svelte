<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // A tiny frequency response (EQ + filters, and the GEQ on an input), as wide as its strip:
  // top of the Live strips and of the All-in-one columns. Read-only.
  import { app } from "../lib/app.svelte";
  import { channelResponse, frequencies } from "../lib/response";
  import { toPos } from "../lib/scale";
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
</script>

<svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={t("graph.aria")}>
  <line x1="0" x2={W} y1={y(0)} y2={y(0)} />
  <path d={curve} />
</svg>

<style>
  svg {
    display: block;
    width: 100%;
    height: var(--mini-height, 32px);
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
</style>
