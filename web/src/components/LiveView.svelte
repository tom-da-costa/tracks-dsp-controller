<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Live" tab: one strip per channel for running a show (meters, gain, mute, indicators).
  // The channels shown are picked in the panel of the mini button (ChannelPicker) and remembered in this browser, shared with
  // Params (same choice, same strip width).
  import { app } from "../lib/app.svelte";
  import { liveHistory, liveResponse, type LiveOption } from "../lib/liveoptions.svelte";
  import { ChannelSelection } from "../lib/selection.svelte";
  import { stripSpace } from "../lib/stripfit";
  import { stripPx, stripWidth } from "../lib/stripwidth.svelte";
  import ChannelPicker from "./ChannelPicker.svelte";
  import LiveStrip from "./LiveStrip.svelte";
  import SideDivider from "./SideDivider.svelte";

  const selection = new ChannelSelection("dsp408.live.hidden");
  const shown = $derived(selection.shown);
  // Strip width, set in the picker's panel: LiveStrip is 132 px, its content
  // narrows down to 60 px.
  const LIVE = { base: 132, min: 60 };
  let rowWidth = $state(0);
  const px = $derived(stripPx(stripWidth, LIVE, stripSpace(rowWidth, shown), shown.length));
  $effect(() => {
    if (stripWidth.fit && px !== undefined) stripWidth.fitted = Math.round((px * 100) / LIVE.base);
  });
</script>

{#snippet check(option: LiveOption, label: string)}
  <label>
    <input
      type="checkbox"
      checked={option.shown}
      disabled={app.screenLocked}
      onchange={(e) => option.set(e.currentTarget.checked)}
    />
    {label}
  </label>
{/snippet}

<div class="live" class:history={liveHistory.shown} class:response={liveResponse.shown}>
  <ChannelPicker {selection} width={stripWidth}>
    {#snippet options()}
      <div class="options">
        {@render check(liveHistory, t("history.title"))}
        {@render check(liveResponse, t("graph.title"))}
      </div>
    {/snippet}
  </ChannelPicker>

  <div class="strips" style:--strip-w={px === undefined ? undefined : `${px}px`} bind:clientWidth={rowWidth}>
    {#each shown as path, i (path)}
      {#if i > 0 && path.startsWith("outputs.") && shown[i - 1]?.startsWith("inputs.")}
        <SideDivider />
      {/if}
      <LiveStrip {path} />
    {:else}
      <p class="muted">{t("common.no_channel")}</p>
    {/each}
  </div>
</div>

<style>
  .live {
    position: relative; /* the picker's button floats over the strips */
    height: 100%;
    display: flex;
    flex-direction: column;
    /* A strip with its fader at its minimum height, and its small graphs with their gaps: below
       that, the page scrolls. */
    --history: 0px;
    --response: 0px;
    min-height: calc(509px + var(--history) + var(--response));
  }
  .history {
    --history: 34px;
  }
  .response {
    --response: 35px;
  }
  .options {
    display: flex;
    flex-wrap: wrap;
    gap: 0 20px;
    padding-top: 4px;
    border-top: 1px solid var(--line);
  }
  label {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 38px;
    font-size: 0.85rem;
  }
  input {
    width: 22px;
    height: 22px;
    margin: 0;
    accent-color: var(--accent);
  }
  .strips {
    flex: 1;
    display: flex;
    gap: 6px; /* STRIP_GAP in lib/stripfit.ts */
    overflow-x: auto;
    overscroll-behavior-x: contain;
    padding-bottom: 6px;
    min-height: 0;
  }
  /* Short screen (a phone in landscape): the strips are tighter (LiveStrip, Strip, Fader). */
  @media (max-height: 499px) {
    .live {
      min-height: 274px;
    }
  }
</style>
