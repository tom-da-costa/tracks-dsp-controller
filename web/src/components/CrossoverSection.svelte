<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  import { app } from "../lib/app.svelte";
  import { inDesk, inStrip } from "../lib/layout";
  import { formatHz, logIndexStep } from "../lib/scale";
  import type { Channel, Filter } from "../lib/types";
  import Field from "./Field.svelte";
  import Section from "./Section.svelte";

  interface Props {
    channel: Channel;
    path: string;
    id?: string;
    title?: string;
  }

  let { channel, path, id = "crossover", title }: Props = $props();

  const vertical = inStrip();
  const desk = inDesk();
  const profile = $derived(app.hello?.profile);
  const editable = $derived(app.editable("crossover"));
  const FILTERS = [
    ["hpf", "xo.hpf", "HP"],
    ["lpf", "xo.lpf", "LP"],
  ] as const;

  function setFilter(which: "hpf" | "lpf", change: Partial<Filter>) {
    void app.set(`${path}.crossover.${which}`, change);
  }
</script>

<Section {id} title={title ?? t("xo.title")} kind="crossover">
  {#if profile}
    <div class:cols={vertical} class:desk>
    {#each FILTERS as [which, titleKey, short] (which)}
      {@const filter = channel.crossover[which]}
      {@const title = t(titleKey)}
      <div class="filter" class:off={!filter.enabled}>
        <div class="head">
          <strong title={title}
            ><span class="full">{title}</span><span class="short">{short}</span></strong
          >
          <select
            value={filter.slope}
            disabled={!editable}
            aria-label={t("xo.slope", { filter: title })}
            onchange={(e) => setFilter(which, { slope: Number((e.currentTarget as HTMLSelectElement).value) })}
          >
            {#each profile.slopes as name, i (i)}
              {#if i > 0}<option value={i}>{name}</option>{/if}
            {/each}
          </select>
          <button
            class="switch"
            class:on={filter.enabled}
            disabled={!editable}
            aria-pressed={filter.enabled}
            aria-label={t(filter.enabled ? "xo.state_on" : "xo.state_off", { filter: title })}
            onclick={() => setFilter(which, { enabled: !filter.enabled })}
            >{filter.enabled ? t("common.on") : t("common.off")}</button
          >
        </div>
        <Field
          label={t("field.frequency")}
          value={filter.freq_hz}
          min={profile.freq_min_hz}
          max={profile.freq_max_hz}
          unit="Hz"
          scale="log"
          next={(v, d) => logIndexStep(v, profile.freq_min_hz, profile.freq_max_hz, profile.freq_steps ?? 300, d)}
          format={formatHz}
          disabled={!editable}
          onchange={(v) => setFilter(which, { freq_hz: v })}
        />
      </div>
    {/each}
    </div>
    {#if !vertical && !desk}
      <p class="hint muted">{t("xo.hint")}</p>
    {/if}
  {/if}
</Section>

<style>
  .filter + .filter {
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
  }
  .desk .filter + .filter {
    margin-top: 5px;
    padding-top: 5px;
  }
  /* Large screen (ChannelDesk): side by side in a wide card. */
  @container card (width >= 480px) {
    .desk {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 24px;
    }
    .desk .filter + .filter {
      margin: 0;
      padding: 0;
      border: none;
    }
  }
  .head {
    display: grid;
    grid-template-columns: 1fr minmax(96px, 120px) auto;
    align-items: center;
    gap: 8px;
  }
  .head select {
    min-height: 36px;
  }
  .short {
    display: none;
  }
  /* In a strip: high-pass and low-pass side by side, each a column: name, on / off, slope,
     frequency. */
  .cols {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(2, 84px);
    justify-content: center;
    gap: 12px;
  }
  .cols .filter {
    position: relative;
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    container-type: inline-size;
  }
  .cols .filter + .filter {
    margin-top: 0;
    padding-top: 0;
    border-top: none;
  }
  .cols .filter + .filter::before {
    content: "";
    position: absolute;
    inset: 0 auto 0 -6.5px; /* the middle of the gap */
    width: var(--hairline);
    background: linear-gradient(to bottom, var(--fade));
  }
  .cols .head {
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
    margin-bottom: 6px;
  }
  .cols .head strong {
    font-size: 0.85rem;
    text-align: center;
    white-space: nowrap;
    overflow: hidden;
  }
  .cols .head .switch {
    order: 1; /* above the slope */
  }
  .cols .head select {
    order: 2;
    min-width: 0;
    padding: 0 2px 0 6px;
    font-size: 0.9rem;
  }
  .cols :global(.vfield) {
    flex: 1;
    height: auto;
    min-height: 0;
  }
  /* Strips of a width set in the picker's panel (ParamStrips): the two filters share it. */
  :global(.sized) .cols {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  :global(.sized) .cols .filter + .filter::before {
    left: -4.5px;
  }
  /* A narrow filter column: HP / LP, and no arrow, so that the slope's name gets the width
     (still a select on tap). */
  @container (width < 80px) {
    .full {
      display: none;
    }
    .short {
      display: inline;
    }
    .cols .head select {
      appearance: none;
      padding: 0 2px;
      font-size: 0.8rem;
      text-align: center;
    }
  }
  /* Short screen (a phone in landscape): the height goes to the slider. The switch is beside the
     name, shortened to HP / LP. */
  @media (max-height: 499px) {
    .cols .full {
      display: none;
    }
    .cols .short {
      display: inline;
    }
    .cols .head {
      grid-template-columns: minmax(0, 1fr) auto;
    }
    .cols .head .switch {
      order: 0;
      padding: 0 8px;
    }
    .cols .head select {
      grid-column: 1 / -1;
    }
    .cols .head .switch,
    .cols .head select {
      min-height: 30px;
    }
  }
  .filter.off :global(.num) {
    color: var(--muted);
  }
  .hint {
    font-size: 0.8rem;
    margin: 8px 0 0;
  }
</style>
