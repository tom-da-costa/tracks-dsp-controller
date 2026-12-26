<script lang="ts">
  import { t, tn } from "../lib/i18n/index.svelte";
  import { app } from "../lib/app.svelte";
  import { usesGain as typeUsesGain } from "../lib/response";
  import { formatDb, formatHz, formatQ, logIndexStep } from "../lib/scale";
  import type { Channel, PeqBand } from "../lib/types";
  import Field from "./Field.svelte";
  import Section from "./Section.svelte";

  interface Props {
    channel: Channel;
    path: string;
    id?: string;
    title?: string;
    /** Channel page: the bands side by side over the whole width, the open one edited below
     * them. Otherwise a list, each band edited in place. */
    horizontal?: boolean;
  }

  let { channel, path, id = "peq", title, horizontal = false }: Props = $props();

  let expanded = $state<number | null>(null);

  const profile = $derived(app.hello?.profile);
  const limits = $derived(app.hello?.limits);
  const editable = $derived(app.editable("peq"));
  const types = $derived(profile?.peq_types ?? []);

  // Gain only matters for peak and shelf filters.
  function usesGain(type: number): boolean {
    return typeUsesGain(types[type] ?? "Peak");
  }

  function setBand(n: number, change: Partial<PeqBand>) {
    void app.set(`${path}.peq.${n}`, change);
  }
</script>

{#snippet toggle(band: PeqBand, n: number)}
  <button
    class="switch"
    class:on={!band.bypass}
    disabled={!editable}
    aria-pressed={!band.bypass}
    aria-label={t(band.bypass ? "peq.band_off" : "peq.band_on", { n: n + 1 })}
    onclick={() => setBand(n, { bypass: !band.bypass })}
    >{band.bypass ? t("common.off") : t("common.on")}</button
  >
{/snippet}

{#snippet editor(band: PeqBand, n: number)}
  {#if profile && limits}
    <label class="choice">
      <span>{t("peq.type")}</span>
      <select
        value={band.type}
        disabled={!editable}
        onchange={(e) => setBand(n, { type: Number((e.currentTarget as HTMLSelectElement).value) })}
      >
        {#each types as name, i (i)}<option value={i}>{name}</option>{/each}
      </select>
    </label>
    <Field
      label={t("field.frequency")}
      value={band.freq_hz}
      min={profile.freq_min_hz}
      max={profile.freq_max_hz}
      unit="Hz"
      scale="log"
      next={(v, d) =>
        logIndexStep(v, profile.freq_min_hz, profile.freq_max_hz, profile.freq_steps ?? 300, d)}
      format={formatHz}
      disabled={!editable}
      onchange={(v) => setBand(n, { freq_hz: v })}
    />
    <Field
      label={t("param.gain")}
      value={band.gain_db}
      min={limits.eq_gain_db[0]}
      max={limits.eq_gain_db[1]}
      unit="dB"
      step={0.1}
      resolution={0.1}
      origin={0}
      format={(v) => formatDb(v)}
      disabled={!editable || !usesGain(band.type)}
      onchange={(v) => setBand(n, { gain_db: v })}
    />
    <Field
      label="Q"
      value={band.q}
      min={profile.q_min}
      max={profile.q_max}
      scale="log"
      next={(v, d) => logIndexStep(v, profile.q_min, profile.q_max, profile.q_steps ?? 100, d)}
      format={formatQ}
      disabled={!editable}
      onchange={(v) => setBand(n, { q: v })}
    />
  {/if}
{/snippet}

<Section {id} title={title ?? tn("peq.title", channel.peq.length)} kind="peq">
  {#snippet actions()}
    <button
      class="switch danger"
      class:on={channel.peq_bypass}
      disabled={!app.editable("peq_bypass")}
      aria-pressed={channel.peq_bypass}
      onclick={() => app.set(`${path}.peq_bypass`, !channel.peq_bypass)}
      title={t("peq.bypass_title")}>{t("peq.bypass")}</button
    >
  {/snippet}
  <div class="peq" class:horizontal class:bypassed={channel.peq_bypass}>
    <ol class="bands">
      {#each channel.peq as band, n (n)}
        <!-- "neutral": on, but a peak / shelf at 0 dB does nothing: greyed like an off band -->
        {@const neutral = !band.bypass && usesGain(band.type) && band.gain_db === 0}
        <li
          class:off={band.bypass}
          class:neutral
          class:open={expanded === n}
          title={neutral ? t("peq.neutral") : undefined}
        >
          <div class="row">
            <button
              class="summary"
              onclick={() => (expanded = expanded === n ? null : n)}
              aria-expanded={expanded === n}
            >
              <span class="n">{n + 1}</span>
              <span class="type">{types[band.type] ?? band.type}</span>
              <span class="num">{formatHz(band.freq_hz)}</span>
              <span class="num gain" class:dim={!usesGain(band.type)}>{formatDb(band.gain_db)}</span>
              <span class="num q">Q {formatQ(band.q)}</span>
            </button>
            {@render toggle(band, n)}
          </div>
          {#if expanded === n && !horizontal}
            <div class="editor">{@render editor(band, n)}</div>
          {/if}
        </li>
      {/each}
    </ol>
    {#if horizontal && expanded !== null && channel.peq[expanded]}
      <div class="editor">{@render editor(channel.peq[expanded]!, expanded)}</div>
    {/if}
  </div>
</Section>

<style>
  .bands {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 6px;
  }
  .bypassed {
    opacity: 0.55;
  }
  li {
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
  }
  li.open {
    border-color: var(--muted);
  }
  .row {
    display: flex;
    align-items: center;
    gap: 6px;
    padding-right: 6px;
  }
  .summary {
    flex: 1;
    min-width: 0;
    display: grid;
    grid-template-columns: 20px minmax(0, 1.4fr) 1fr 1fr 1fr;
    align-items: center;
    gap: 6px;
    border: none;
    background: none;
    text-align: left;
    padding: 0 8px;
    font-size: 0.85rem;
  }
  .n {
    color: var(--muted);
    font-weight: 700;
  }
  .type {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .num {
    font-variant-numeric: tabular-nums;
    text-align: right;
  }
  .dim {
    color: var(--muted);
  }
  li.off .summary,
  li.neutral .summary {
    color: var(--muted);
  }
  li.neutral .switch.on {
    opacity: 0.45;
  }
  .editor {
    padding: 4px 10px 10px;
    border-top: 1px solid var(--line);
  }
  .choice {
    display: grid;
    grid-template-columns: minmax(80px, 120px) 1fr;
    align-items: center;
    gap: 6px;
    padding: 6px 0;
    color: var(--muted);
    font-size: 0.9rem;
  }
  .choice select {
    min-height: 36px;
    color: var(--text);
  }
  /* Horizontal: one tile per band, all on one row when there is room, else rows of 5 or 3. */
  .horizontal {
    container-type: inline-size;
  }
  .horizontal .bands {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .horizontal .row {
    flex-direction: column;
    align-items: stretch;
    padding: 0 4px 4px;
  }
  .horizontal .summary {
    grid-template-columns: auto minmax(0, 1fr);
    gap: 2px 6px;
    padding: 6px 2px 0;
  }
  .horizontal .type {
    grid-column: 1 / -1;
    font-size: 0.72rem;
    line-height: 1.6;
    text-align: right;
  }
  .horizontal .num {
    grid-column: 1 / -1;
  }
  .horizontal .choice {
    align-self: start;
  }
  .horizontal .editor {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr));
    gap: 0 24px;
    margin-top: 6px;
    border: 1px solid var(--muted);
    border-radius: var(--radius);
    background: var(--panel-2);
  }
  @container (min-width: 400px) {
    .horizontal .bands {
      grid-template-columns: repeat(5, minmax(0, 1fr));
    }
  }
  @container (min-width: 700px) {
    .horizontal .bands {
      grid-template-columns: none;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
    }
  }
  @container (min-width: 1000px) {
    .horizontal .type {
      grid-column: auto; /* beside the number */
      font-size: inherit;
      line-height: inherit;
    }
  }
</style>
