<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Params" tab: one sub-tab per setting, each showing that setting on the channels picked with
  // the button beside them (one choice for every setting, the same as Live's, remembered in
  // this browser). Link and Matrix have tabs of their own.
  import { app } from "../lib/app.svelte";
  import { links } from "../lib/links.svelte";
  import { nav, PARAM_SCOPE, PARAM_TABS } from "../lib/nav.svelte";
  import { ChannelSelection } from "../lib/selection.svelte";
  import { stripWidth } from "../lib/stripwidth.svelte";
  import ChannelPicker from "./ChannelPicker.svelte";
  import ChipBar from "./ChipBar.svelte";
  import DelayTimeline from "./DelayTimeline.svelte";
  import Mixer from "./Mixer.svelte";
  import ParamBlock from "./ParamBlock.svelte";
  import ParamStrips from "./ParamStrips.svelte";
  import ResponseGraph from "./ResponseGraph.svelte";

  // Settings shown as one strip per channel, like the mixer (as Gain is, Mixer); the delays on a
  // common time axis; EQ as one response graph per channel (bands dragged on it) with its band list (type, on / off, values); GEQ as cards.
  const STRIPS = new Set(["filters", "comp", "limit", "gate"]);

  // The same choice as Live's.
  const selection = new ChannelSelection("dsp408.live.hidden");
  const scope = $derived(PARAM_SCOPE[nav.param]);
  /** The setting exists on one side only (compressor on outputs, gate on inputs…). */
  const side = $derived(scope === "all" ? undefined : scope);
  const paths = $derived(selection.shown.filter((p) => !side || p.startsWith(`${side}.`)));

  function title(path: string): string {
    return `${links.slot(path)} · ${links.name(path)}${links.mark(path)}`;
  }
</script>

<div class="bar">
  <div class="tabs">
    <ChipBar
      items={PARAM_TABS.map(([key, label]) => ({ key, label: t(label) }))}
      selected={nav.param}
      onselect={(k) => nav.selectParam(k as typeof nav.param)}
      label={t("params.setting")}
    />
  </div>
  <ChannelPicker
    {selection}
    {side}
    inline
    width={nav.param === "gain" || STRIPS.has(nav.param) ? stripWidth : undefined}
  />
</div>

{#if nav.param === "gain"}
  <Mixer {paths} />
{:else if nav.param === "delay"}
  <DelayTimeline {paths} />
{:else if nav.param === "eq"}
  <div class="graphs">
    {#each paths as path (path)}
      <div class="graph-block" style:--ch={app.color(path)}>
        <ResponseGraph {path} compact title={title(path)} />
        <ParamBlock param="eq" {path} />
      </div>
    {:else}
      <p class="muted">{t("common.no_channel")}</p>
    {/each}
  </div>
{:else}
  {#if STRIPS.has(nav.param)}
    <ParamStrips param={nav.param} {paths} />
  {:else}
    <div class="cards">
      {#each paths as path (path)}
        <div class="block" style:--ch={app.color(path)}>
          <ParamBlock param={nav.param} {path} title={title(path)} />
        </div>
      {:else}
        <p class="muted">{t("common.no_channel")}</p>
      {/each}
    </div>
  {/if}
{/if}

<style>
  /* The settings (46 px: the strip views take the rest of the page), then the picker's button. */
  .bar {
    position: relative; /* the picker's panel opens under it */
    display: flex;
    align-items: flex-start;
    gap: 8px;
  }
  .tabs {
    flex: 1;
    min-width: 0;
  }
  .graphs {
    /* one graph per row, the whole width (never wider than the page) */
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
  }
  .graph-block {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 6px;
  }
  .graph-block > :global(.card) {
    margin: 0;
  }
  /* The band list in columns: the graph above takes the whole width. */
  .graph-block :global(ol.bands) {
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
    align-items: start;
  }
  .graph-block > :global(.graph h2) {
    padding: 2px 10px;
    border: 2px solid var(--ch);
    border-radius: var(--radius);
    color: var(--ch);
  }
  .cards {
    columns: 3 360px;
    column-gap: 10px;
  }
  .block {
    break-inside: avoid;
  }
  .block > :global(.card .title) {
    margin: 6px 0;
    padding: 4px 10px;
    border: 2px solid var(--ch);
    border-radius: var(--radius);
    color: var(--ch);
  }
</style>
