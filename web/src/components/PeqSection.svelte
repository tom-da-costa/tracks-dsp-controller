<script lang="ts">
  import { t, tn } from "../lib/i18n/index.svelte";
  // The EQ bands of one channel as a list, each edited in place (All-in-one).
  import { app } from "../lib/app.svelte";
  import { usesGain as typeUsesGain } from "../lib/response";
  import { formatDb, formatHz, formatQ } from "../lib/scale";
  import type { Channel, PeqBand } from "../lib/types";
  import BandEditor from "./BandEditor.svelte";
  import Section from "./Section.svelte";

  interface Props {
    channel: Channel;
    path: string;
    id?: string;
    title?: string;
  }

  let { channel, path, id = "peq", title }: Props = $props();

  let expanded = $state<number | null>(null);

  const profile = $derived(app.hello?.profile);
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
  <div class:bypassed={channel.peq_bypass}>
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
          {#if expanded === n}
            <div class="editor hfields"><BandEditor {band} {n} {path} /></div>
          {/if}
        </li>
      {/each}
    </ol>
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
</style>
