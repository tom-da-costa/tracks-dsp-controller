<script lang="ts">
  import { t, tn } from "../lib/i18n/index.svelte";
  // The EQ of one channel, in one card (Params › EQ and the channel page): its response graph, its
  // bands side by side (one tile each, on two lines) and, always shown, the settings of the band
  // selected. A band is selected by its tile or by its marker on the graph.
  import { app } from "../lib/app.svelte";
  import { inDesk } from "../lib/layout";
  import { usesGain } from "../lib/response";
  import { formatDb, formatHz, formatQ } from "../lib/scale";
  import type { Channel } from "../lib/types";
  import BandEditor from "./BandEditor.svelte";
  import ResponseGraph from "./ResponseGraph.svelte";
  import Section from "./Section.svelte";

  interface Props {
    path: string;
    /** Section id of the bands, for their open/closed state. */
    id?: string;
    /** Title of the graph; "Frequency response" by default. */
    title?: string;
    /** Params › EQ: without the graph's "Compare with" row and its note, and the bands can be
     * folded. */
    compact?: boolean;
    /** False: the graph alone (channel page of a large screen, another tab shown). */
    bands?: boolean;
  }

  let { path, id = `eq@${path}`, title, compact = false, bands = true }: Props = $props();

  const channel = $derived.by<Channel | undefined>(() => {
    const [side, n] = path.split(".");
    return (side === "inputs" ? app.device?.inputs : app.device?.outputs)?.[Number(n)];
  });
  const types = $derived(app.hello?.profile.peq_types ?? []);
  const editable = $derived(app.editable("peq"));

  const desk = inDesk();
  let picked = $state(0);
  /** Another DSP model may have fewer bands. */
  const selected = $derived(Math.min(picked, (channel?.peq.length ?? 1) - 1));
</script>

{#if channel}
  <div class="card channel" class:desk>
    <ResponseGraph {path} {compact} {title} {selected} onselect={(n) => (picked = n)} />
    {#if bands}
    <Section {id} title={tn("peq.title", channel.peq.length)} kind="peq" fixed={!compact}>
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
      <div class="eq" class:bypassed={channel.peq_bypass}>
        <ol>
          {#each channel.peq as band, n (n)}
            {@const gain = usesGain(types[band.type] ?? "Peak")}
            <!-- "neutral": on, but a peak / shelf at 0 dB does nothing: greyed like an off band -->
            {@const neutral = !band.bypass && gain && band.gain_db === 0}
            <li
              class:selected={selected === n}
              class:off={band.bypass}
              class:neutral
              title={neutral ? t("peq.neutral") : undefined}
            >
              <button class="tile" aria-pressed={selected === n} onclick={() => (picked = n)}>
                <span class="head">
                  <span class="n">{n + 1}</span>
                  <span class="type">{types[band.type] ?? band.type}</span>
                </span>
                <span class="values">
                  <span>{formatHz(band.freq_hz)}</span>
                  <span class:dim={!gain}>{formatDb(band.gain_db)}</span>
                  <span><span class="q">Q&nbsp;</span>{formatQ(band.q)}</span>
                </span>
              </button>
              <button
                class="switch"
                class:on={!band.bypass}
                disabled={!editable}
                aria-pressed={!band.bypass}
                aria-label={t(band.bypass ? "peq.band_off" : "peq.band_on", { n: n + 1 })}
                onclick={() => app.set(`${path}.peq.${n}`, { bypass: !band.bypass })}
                >{band.bypass ? t("common.off") : t("common.on")}</button
              >
            </li>
          {/each}
        </ol>
        {#each channel.peq[selected] ? [selected] : [] as n (n)}
          <!-- keyed: an editor per band (BandEditor) -->
          <div class="editor hfields-grid" role="group" aria-label={t("graph.band", { n: n + 1 })}>
            <BandEditor band={channel.peq[n]!} {n} {path} />
          </div>
        {/each}
      </div>
    </Section>
    {/if}
  </div>
{/if}

<style>
  /* One card for the graph and its bands: the section drops its own. */
  .channel {
    padding: 10px 12px;
  }
  .channel > :global(section.card) {
    margin: 4px 0 0;
    padding: 0;
    border: none;
    background: none;
  }
  .desk {
    height: 100%;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .desk > :global(section.card) {
    flex: none; /* the graph takes the rest */
  }
  .eq {
    container-type: inline-size;
  }
  .bypassed {
    opacity: 0.55;
  }
  ol {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
    gap: 6px;
  }
  li {
    position: relative; /* the switch is over the tile's corner */
    min-width: 0;
    container-type: inline-size;
  }
  .tile {
    width: 100%;
    display: grid;
    gap: 4px;
    padding: 4px 8px 6px;
    background: var(--panel-2);
    font-size: 0.85rem;
    text-align: left;
  }
  li.selected .tile {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .head {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 32px;
    padding-right: 50px; /* the switch */
  }
  .n {
    color: var(--muted);
    font-weight: 700;
  }
  li.selected .n {
    color: var(--accent);
  }
  .type {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .values {
    display: flex;
    justify-content: space-between;
    gap: 4px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .dim,
  li.off .tile,
  li.neutral .tile {
    color: var(--muted);
  }
  li .switch {
    position: absolute;
    top: 5px;
    right: 5px;
    min-width: 46px;
    min-height: 32px;
    padding: 0 6px;
  }
  li.neutral .switch.on {
    opacity: 0.45;
  }
  .editor {
    grid-template-columns: minmax(0, 1fr);
    margin-top: 6px;
    padding: 4px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel-2);
  }
  @container (min-width: 480px) {
    .editor {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  /* Room for the four settings, then for every band on one row. */
  @container (min-width: 780px) {
    .editor {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .editor > :global(.choice) {
      grid-template-columns: auto minmax(0, 1fr);
    }
  }
  @container (min-width: 860px) {
    ol {
      grid-template-columns: none;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
    }
  }
  /* A narrow tile (two per row on a phone, 9 bands on one row on a tablet). */
  @container (width < 138px) {
    .tile {
      padding-inline: 6px;
      font-size: 0.72rem;
    }
    .head {
      gap: 4px;
      padding-right: 40px;
    }
    li .switch {
      min-width: 38px;
      padding: 0 2px;
      font-size: 0.75rem;
    }
  }
  @container (width < 106px) {
    .q {
      display: none;
    }
  }
</style>
