<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Delay of one channel, in milliseconds and as a distance. The slider covers the range set
  // under it or beside the title (lib/delayrange), − / + and a typed value the DSP's whole range.
  import { app } from "../lib/app.svelte";
  import { delayRange } from "../lib/delayrange.svelte";
  import { sampleStep } from "../lib/scale";
  import type { Channel } from "../lib/types";
  import DelayZoom from "./DelayZoom.svelte";
  import Field from "./Field.svelte";
  import Section from "./Section.svelte";

  interface Props {
    channel: Channel;
    path: string;
    id?: string;
    title?: string;
    /** The slider's range is set beside the title (channel page) instead of under the slider. */
    rangeInTitle?: boolean;
  }

  let { channel, path, id = "delay", title, rangeInTitle = false }: Props = $props();

  const limits = $derived(app.hello?.limits);
  const maxMs = $derived(app.hello?.profile.delay_max_ms ?? 680);
  const editable = $derived(app.editable("delay_ms"));
  // The DSP stores the delay in samples: − / + move by one sample (about 0.010 ms, 3.6 mm).
  const rate = $derived(app.hello?.profile.delay_sample_rate_hz ?? 96000);

  // The range stays still under the knob while it is dragged.
  let frozen = $state<number | null>(null);
  const end = $derived(frozen ?? delayRange.resolve([channel.delay_ms], maxMs));
</script>

{#snippet range()}
  <!-- From 0: "10 ms" alone beside the title would read as the delay. -->
  <div class="in-title"><DelayZoom {end} text={`0–${end} ms`} /></div>
{/snippet}

<Section {id} title={title ?? t("param.delay")} kind="delay_ms" actions={rangeInTitle ? range : undefined}>
  {#if limits}
    {@const c = limits.speed_of_sound_m_s}
    <Field
      label={t("param.delay")}
      value={channel.delay_ms}
      min={0}
      max={maxMs}
      sliderMax={end}
      unit="ms"
      next={(v, d) => sampleStep(v, rate, d)}
      digits={3}
      disabled={!editable}
      onpreview={(v) => (frozen = v === null ? null : end)}
      onchange={(v) => app.set(`${path}.delay_ms`, v)}
    />
    {#if !rangeInTitle}
      <div class="range">
        <span class="muted">{t("delay.range")}</span>
        <DelayZoom {end} text={`${end} ms`} />
      </div>
    {/if}
    {#if channel.delay_ms > end}<p class="hint muted">{t("delay.beyond")}</p>{/if}
    <Field
      label={t("delay.distance")}
      value={(channel.delay_ms * c) / 1000}
      min={0}
      max={(maxMs * c) / 1000}
      unit="m"
      next={(m, d) => (sampleStep((m * 1000) / c, rate, d) * c) / 1000}
      digits={3}
      slider={false}
      disabled={!editable}
      onchange={(m) => app.set(`${path}.delay_ms`, (m * 1000) / c)}
    />
  {/if}
</Section>

<style>
  .range {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 4px 8px;
    font-size: 0.8rem;
  }
  /* At the right end, as the slider's, even when it wraps under the label. */
  .range > :global(.zoom) {
    margin-left: auto;
  }
  /* Phone: tighter, to fit beside the title. */
  @media (max-width: 499px) {
    .in-title > :global(.zoom) {
      gap: 2px;
    }
    .in-title :global(button) {
      min-width: 30px;
      padding: 0 5px;
    }
    .in-title :global(.auto) {
      margin-left: 0;
    }
    .in-title :global(output) {
      font-size: 0.75rem;
    }
  }
  .hint {
    font-size: 0.8rem;
    margin: 6px 0 0;
  }
</style>
