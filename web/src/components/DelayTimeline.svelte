<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Params › Delay: when each channel plays. One horizontal fader per channel on a common time
  // axis, whose end is set at its right (DelayZoom), with the exact value beside it in ms or
  // in metres.
  import { app } from "../lib/app.svelte";
  import { delayRange, delayTicks, type DelayUnit } from "../lib/delayrange.svelte";
  import { links } from "../lib/links.svelte";
  import { nav } from "../lib/nav.svelte";
  import { sampleStep } from "../lib/scale";
  import type { Channel } from "../lib/types";
  import ChipBar from "./ChipBar.svelte";
  import DelayZoom from "./DelayZoom.svelte";
  import Field from "./Field.svelte";
  import Slider from "./Slider.svelte";

  interface Props {
    /** Channels to show, in order. */
    paths: string[];
  }

  let { paths }: Props = $props();

  const maxMs = $derived(app.hello?.profile.delay_max_ms ?? 680);
  // The DSP stores the delay in samples: − / + move by one sample (about 0.010 ms, 3.6 mm).
  const rate = $derived(app.hello?.profile.delay_sample_rate_hz ?? 96000);
  const c = $derived(app.hello?.limits.speed_of_sound_m_s ?? 343);
  const editable = $derived(app.editable("delay_ms"));
  const metres = $derived(delayRange.unit === "m");

  function channelOf(path: string): Channel | undefined {
    const [side, n] = path.split(".");
    return (side === "inputs" ? app.device?.inputs : app.device?.outputs)?.[Number(n)];
  }
  const rows = $derived(
    paths.flatMap((path) => {
      const channel = channelOf(path);
      return channel ? [{ path, ms: channel.delay_ms }] : [];
    }),
  );

  /** Values of the faders being dragged, until the DSP has them. */
  let previews = $state<Record<string, number>>({});
  // The axis stays still under a fader being dragged.
  let frozen = $state<number | null>(null);
  const wanted = $derived(delayRange.resolve(rows.map((r) => r.ms), maxMs));
  const dragging = $derived(rows.some((r) => r.path in previews));
  const end = $derived(dragging && frozen !== null ? frozen : wanted);
  const ticks = $derived(delayTicks(end));

  function preview(path: string, ms: number | null) {
    if (ms === null) {
      delete previews[path];
    } else {
      if (!dragging) frozen = end;
      previews[path] = ms;
    }
  }

  function step(path: string, ms: number, count: number) {
    let next = ms;
    for (let i = 0; i < Math.abs(count); i++) next = sampleStep(next, rate, count > 0 ? 1 : -1);
    set(path, Math.min(maxMs, next));
  }

  const set = (path: string, ms: number) => void app.set(`${path}.delay_ms`, ms);
  const toMetres = (ms: number) => (ms * c) / 1000;
  const toMs = (m: number) => (m * 1000) / c;
  const place = (ms: number) => `${(ms / end) * 100}%`;
  const metresLabel = (ms: number) => Number(toMetres(ms).toPrecision(2)).toString();
</script>

{#if rows.length}
  <div class="timeline card">
    <div class="row axis">
      <div class="unit">
        <ChipBar
          items={[
            { key: "ms", label: "ms" },
            { key: "m", label: "m" },
          ]}
          selected={delayRange.unit}
          onselect={(key) => delayRange.setUnit(key as DelayUnit)}
          label={t("delay.unit")}
        />
      </div>
      <div class="slide" aria-hidden="true">
        <div class="ticks">
          {#each ticks as ms (ms)}
            <span style:left={place(ms)}>{metres ? metresLabel(ms) : ms}</span>
          {/each}
        </div>
      </div>
      <div class="end">
        <DelayZoom {end} text={metres ? `${metresLabel(end)} m` : `${end} ms`} />
      </div>
    </div>
    {#each rows as { path, ms }, i (path)}
      {@const shown = previews[path] ?? ms}
      {@const beyond = ms > end}
      <div
        class="row"
        data-path={path}
        class:side={i > 0 && path.startsWith("outputs.") && rows[i - 1]?.path.startsWith("inputs.")}
        style:--ch={app.color(path)}
      >
        <button class="name" onclick={() => nav.open(path)} title={t("common.open_channel")}>
          <span>{links.slot(path)}{links.mark(path)}</span> <strong>{links.name(path)}</strong>
        </button>
        <span class="other">{metres ? `${shown.toFixed(3)} ms` : `${toMetres(shown).toFixed(3)} m`}</span>
        <div class="slide" class:beyond title={beyond ? t("delay.beyond") : undefined}>
          <div class="ticks" aria-hidden="true">
            {#each ticks as tick (tick)}<i style:left={place(tick)}></i>{/each}
          </div>
          <Slider
            value={ms}
            min={0}
            max={end}
            graduations="none"
            label={`${links.slot(path)} ${t("param.delay")}`}
            disabled={!editable || beyond}
            onstep={(count) => step(path, ms, count)}
            onpreview={(v) => preview(path, v)}
            onchange={(v) => set(path, v)}
          />
        </div>
        <div class="num">
          {#if metres}
            <Field
              label={`${links.slot(path)} ${t("delay.distance")}`}
              value={toMetres(shown)}
              min={0}
              max={toMetres(maxMs)}
              unit="m"
              next={(m, d) => toMetres(sampleStep(toMs(m), rate, d))}
              digits={3}
              slider={false}
              disabled={!editable}
              onchange={(m) => set(path, toMs(m))}
            />
          {:else}
            <Field
              label={`${links.slot(path)} ${t("param.delay")}`}
              value={shown}
              min={0}
              max={maxMs}
              unit="ms"
              next={(v, d) => sampleStep(v, rate, d)}
              digits={3}
              slider={false}
              disabled={!editable}
              onchange={(v) => set(path, v)}
            />
          {/if}
        </div>
      </div>
    {/each}
  </div>
{:else}
  <p class="muted">{t("common.no_channel")}</p>
{/if}

<style>
  .unit :global(.chips) {
    margin: 0;
    padding: 0;
  }
  .unit :global(.chips button) {
    min-height: 32px;
    font-size: 0.8rem;
  }
  .timeline {
    container-type: inline-size;
    padding: 6px 10px;
  }
  .row {
    display: grid;
    grid-template-columns: 150px minmax(0, 1fr) 200px 72px;
    grid-template-areas: "name slide num other";
    align-items: center;
    gap: 0 8px;
  }
  .row + .row {
    border-top: 1px solid var(--line);
  }
  .row.side {
    border-top: 3px double var(--muted); /* inputs | outputs */
  }
  .axis {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--panel);
    color: var(--muted);
    font-size: 0.7rem;
    font-variant-numeric: tabular-nums;
  }
  .axis .slide {
    height: 20px;
  }
  .unit {
    grid-area: name;
  }
  .end {
    grid-area: num / num / other / other;
    justify-self: start;
  }
  .axis .ticks span {
    line-height: 20px;
    position: absolute;
    transform: translateX(-50%);
  }
  .name {
    grid-area: name;
    min-width: 0;
    min-height: 36px;
    padding: 2px 8px;
    border: 2px solid var(--ch);
    color: var(--ch);
    text-align: left;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .name span {
    font-size: 0.75rem;
  }
  .slide {
    grid-area: slide;
    position: relative;
    align-self: stretch;
    display: grid;
    align-content: center;
  }
  /* The slider's track: its own padding (Slider) taken off. */
  .ticks {
    position: absolute;
    inset: 0 16px;
    pointer-events: none;
  }
  .ticks i {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 1px;
    background: rgba(255, 255, 255, 0.1);
  }
  .ticks i:first-child {
    background: rgba(255, 255, 255, 0.35);
  }
  /* The channel's colour, as on its strip. */
  .slide :global(.fill) {
    background: color-mix(in srgb, var(--ch) 65%, transparent);
  }
  .slide :global(.knob::after) {
    background: var(--ch);
  }
  .beyond :global(.fill) {
    opacity: 0.4;
  }
  .beyond::after {
    content: "»";
    position: absolute;
    right: 0;
    color: var(--warn);
    font-weight: 700;
  }
  .num {
    grid-area: num;
  }
  /* The label is only read out: the row already names the channel. */
  .num :global(.field) {
    grid-template-columns: 40px 1fr 40px;
    grid-template-areas: "minus value plus";
  }
  .num :global(.field .label) {
    display: none;
  }
  .other {
    grid-area: other;
    color: var(--muted);
    font-size: 0.75rem;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  /* Phone: the fader under the name and the value, on the whole width. */
  @container (width < 640px) {
    .row {
      grid-template-columns: minmax(0, 1fr) 144px;
      grid-template-areas: "name num" "other num" "slide slide";
      padding-top: 4px;
    }
    .name {
      min-height: 28px;
      padding: 1px 6px;
      font-size: 0.85rem;
    }
    .num :global(.field) {
      grid-template-columns: 36px minmax(0, 1fr) 36px;
      gap: 2px 4px;
    }
    .num :global(.field .value) {
      padding: 0 2px;
    }
    .other {
      padding-left: 10px;
    }
    .axis {
      grid-template-columns: auto minmax(0, 1fr);
      grid-template-areas: "name num" "slide slide";
    }
    .end {
      grid-area: num;
      justify-self: end;
    }
    /* Unit and zoom on one line. */
    .unit :global(.chips) {
      gap: 4px;
    }
    .unit :global(.chips button) {
      padding: 0 8px;
    }
    .end :global(.zoom) {
      gap: 2px;
    }
    .end :global(.zoom button) {
      min-width: 32px;
      padding: 0 5px;
    }
    .end :global(.zoom output) {
      min-width: 46px;
    }
  }
</style>
