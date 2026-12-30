<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Params" tab: one setting, picked in the sub-tabs of the rail (App.svelte), on the channels
  // picked with the button at the top right (one choice for every setting, the same as Live's,
  // remembered in this browser). Link and Routing are edited for a whole side or the whole
  // system: every channel is shown.
  import { tick } from "svelte";
  import { app } from "../lib/app.svelte";
  import { links } from "../lib/links.svelte";
  import { nav, PARAM_SCOPE } from "../lib/nav.svelte";
  import { ChannelSelection } from "../lib/selection.svelte";
  import { stripWidth } from "../lib/stripwidth.svelte";
  import ChannelPicker from "./ChannelPicker.svelte";
  import DelayTimeline from "./DelayTimeline.svelte";
  import EqChannel from "./EqChannel.svelte";
  import LinkEditor from "./LinkEditor.svelte";
  import Matrix from "./Matrix.svelte";
  import Mixer from "./Mixer.svelte";
  import ParamBlock from "./ParamBlock.svelte";
  import ParamStrips from "./ParamStrips.svelte";

  // Settings shown as one strip per channel, like the mixer (as Gain is, Mixer); the delays on a
  // common time axis; EQ as one response graph per channel (bands dragged on it) with its bands
  // and the settings of the one selected; GEQ as cards, one above the other.
  const STRIPS = new Set(["filters", "comp", "limit", "gate"]);
  const strips = $derived(nav.param === "gain" || STRIPS.has(nav.param));

  // The same choice as Live's.
  const selection = new ChannelSelection("dsp408.live.hidden");
  const scope = $derived(PARAM_SCOPE[nav.param]);
  /** The setting exists on one side only (compressor on outputs, gate on inputs…). */
  const side = $derived(scope === "all" ? undefined : scope);
  const paths = $derived(selection.shown.filter((p) => !side || p.startsWith(`${side}.`)));

  // Opened from a channel's page: that channel in view (its link group's, when merging), if shown.
  $effect(() => {
    if (nav.reveal === null) return;
    const path = links.lead(nav.reveal);
    nav.reveal = null;
    void tick().then(() =>
      document.querySelector(`[data-path="${path}"]`)?.scrollIntoView({ block: "start", inline: "nearest" }),
    );
  });

  function title(path: string): string {
    return `${links.slot(path)} · ${links.name(path)}${links.mark(path)}`;
  }
</script>

{#if nav.param === "link"}
  <LinkEditor />
{:else if nav.param === "matrix"}
  <Matrix />
{:else if strips}
  <div class="strips">
    <ChannelPicker {selection} {side} width={stripWidth} />
    {#if nav.param === "gain"}
      <Mixer {paths} />
    {:else}
      <ParamStrips param={nav.param} {paths} />
    {/if}
  </div>
{:else}
  <!-- Controls up to the top right corner: the button has a row of its own. -->
  <div class="bar"><ChannelPicker {selection} {side} inline /></div>
{/if}

{#if nav.param === "delay"}
  <DelayTimeline {paths} />
{:else if nav.param === "eq"}
  <div class="graphs">
    {#each paths as path (path)}
      <div class="graph-block" data-path={path} style:--ch={app.color(path)}>
        <EqChannel {path} title={title(path)} compact />
      </div>
    {:else}
      <p class="muted">{t("common.no_channel")}</p>
    {/each}
  </div>
{:else if nav.param === "geq"}
  <div>
    {#each paths as path (path)}
      <div class="block" data-path={path} style:--ch={app.color(path)}>
        <ParamBlock param="geq" {path} title={title(path)} />
      </div>
    {:else}
      <p class="muted">{t("common.no_channel")}</p>
    {/each}
  </div>
{/if}

<style>
  /* The strips take the whole page; the picker's button floats over them, as in Live. */
  .strips {
    position: relative;
    height: 100%;
  }
  .bar {
    position: relative; /* the picker's panel opens under it */
    display: flex;
    justify-content: flex-end;
    margin-bottom: 8px;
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
  }
  .graph-block > :global(.card) {
    margin: 0;
  }
  .graph-block :global(.graph h2) {
    padding: 2px 10px;
    border: 2px solid var(--ch);
    border-radius: var(--radius);
    color: var(--ch);
  }
  .block > :global(.card .title) {
    margin: 6px 0;
    padding: 4px 10px;
    border: 2px solid var(--ch);
    border-radius: var(--radius);
    color: var(--ch);
  }
</style>
