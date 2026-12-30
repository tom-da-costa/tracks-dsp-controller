<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  import { app } from "../lib/app.svelte";
  import { inDesk } from "../lib/layout";
  import { formatDb, formatGeqFreq, GEQ_FREQS, snap } from "../lib/scale";
  import type { InputChannel } from "../lib/types";
  import Field from "./Field.svelte";
  import Section from "./Section.svelte";
  import Slider from "./Slider.svelte";

  interface Props {
    channel: InputChannel;
    path: string;
    id?: string;
    title?: string;
    startOpen?: boolean;
  }

  let { channel, path, id = "geq", title, startOpen = true }: Props = $props();

  const desk = inDesk();
  let selected = $state(17); // 1 kHz
  let confirmFlat = $state(false);

  const limits = $derived(app.hello?.limits);
  const editable = $derived(app.editable("geq"));
  const flat = $derived(channel.geq.every((g) => g === 0));

  function setBand(n: number, db: number) {
    void app.set(`${path}.geq.${n}`, db);
  }

  async function resetFlat() {
    confirmFlat = false;
    await Promise.all(channel.geq.map((g, n) => (g === 0 ? true : app.set(`${path}.geq.${n}`, 0))));
  }

  function label(n: number): string {
    return `${formatGeqFreq(GEQ_FREQS[n] ?? 0)} Hz`;
  }
</script>

{#snippet picked()}
  {#if limits}
    <Field
      label={label(selected)}
      value={channel.geq[selected] ?? 0}
      min={limits.eq_gain_db[0]}
      max={limits.eq_gain_db[1]}
      unit="dB"
      step={0.1}
      resolution={0.1}
      origin={0}
      format={(v) => formatDb(v)}
      slider={false}
      disabled={!editable}
      onchange={(v) => setBand(selected, v)}
    />
  {/if}
{/snippet}

<Section {id} title={title ?? t("geq.title")} kind="geq" {startOpen}>
  {#snippet actions()}
    {#if desk}<div class="beside">{@render picked()}</div>{/if}
    {#if confirmFlat}
      <button class="small danger" onclick={resetFlat}>{t("geq.reset")}</button>
      <button class="small" onclick={() => (confirmFlat = false)}>{t("common.cancel")}</button>
    {:else}
      <button class="small" disabled={!editable || flat} onclick={() => (confirmFlat = true)}
        >{t("geq.flat")}</button
      >
    {/if}
  {/snippet}
  {#if limits}
    {@const [min, max] = limits.eq_gain_db}
    <div class="bands" class:desk role="group" aria-label={t("geq.bands")}>
      {#each channel.geq as gain, n (n)}
        <div class="band" class:selected={selected === n}>
          <button class="val" onclick={() => (selected = n)} aria-label={t("geq.select", { band: label(n) })}
            >{formatDb(gain)}</button
          >
          <div class="slot">
            <Slider
              vertical
              graduations="marks"
              value={gain}
              {min}
              {max}
              origin={0}
              label={`GEQ ${label(n)}`}
              disabled={!editable}
              quantize={(v) => snap(v, min, max, 0.5)}
              onstep={(d) => setBand(n, snap(gain + d * 0.1, min, max, 0.1))}
              onpreview={() => (selected = n)}
              onchange={(v) => setBand(n, v)}
            />
          </div>
          <span class="freq">{formatGeqFreq(GEQ_FREQS[n] ?? 0)}</span>
        </div>
      {/each}
    </div>
    {#if !desk}<div class="pick">{@render picked()}</div>{/if}
  {/if}
</Section>

<style>
  .bands {
    display: flex;
    gap: 2px;
    overflow-x: auto;
    overscroll-behavior-x: contain;
    padding-bottom: 6px;
    margin-bottom: 6px;
  }
  /* The bands share the width; where there is not enough of it, the row scrolls. */
  .band {
    flex: 1 0 40px;
    display: flex;
    flex-direction: column;
    align-items: center;
    border-radius: 6px;
    position: relative;
  }
  /* A fine line between two bands, in the middle of the gap. */
  .band + .band::before {
    content: "";
    position: absolute;
    inset: 0 auto 0 -1.5px;
    width: var(--hairline);
    background: linear-gradient(to bottom, var(--fade));
  }
  .band.selected {
    background: var(--panel-2);
  }
  .val {
    min-height: 28px;
    width: 100%;
    padding: 0;
    border: none;
    background: none;
    font-size: 0.7rem;
    font-variant-numeric: tabular-nums;
  }
  .slot {
    height: 180px;
  }
  /* Large screen (ChannelDesk): a low card, with the band selected beside the title. */
  .desk {
    margin-bottom: 0;
    padding-bottom: 0;
  }
  .beside {
    width: 270px;
  }
  .desk .slot {
    height: 88px;
  }
  .desk .val {
    min-height: 22px;
  }
  .freq {
    font-size: 0.7rem;
    color: var(--muted);
    padding: 2px 0 4px;
  }
  .band.selected .freq {
    color: var(--accent);
  }
  /* On a wide card, the value stays next to its label. */
  .pick {
    max-width: 380px;
  }
  .small {
    min-height: 32px;
    padding: 0 10px;
    font-size: 0.85rem;
  }
</style>
