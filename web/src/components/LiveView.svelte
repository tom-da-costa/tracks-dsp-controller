<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Live" tab: one strip per channel for running a show (meters, gain, mute, indicators).
  // The channels shown are picked in the panel of the mini button (ChannelPicker) and remembered in this browser, shared with
  // Params (same choice, same strip width).
  import { app } from "../lib/app.svelte";
  import { liveHistory } from "../lib/livehistory.svelte";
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

<div class="live" class:history={liveHistory.shown}>
  <ChannelPicker {selection} width={stripWidth}>
    {#snippet options()}
      <label class="check">
        <input
          type="checkbox"
          checked={liveHistory.shown}
          disabled={app.screenLocked}
          onchange={(e) => liveHistory.set(e.currentTarget.checked)}
        />
        {t("history.title")}
      </label>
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
    /* A strip with its fader at its minimum height: below that, the page scrolls. */
    min-height: 544px;
  }
  .live.history {
    min-height: 578px; /* and its level history (MiniHistory and a gap) */
  }
  .check {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 38px;
    padding-top: 8px;
    border-top: 1px solid var(--line);
    font-size: 0.85rem;
  }
  .check input {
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
    .live,
    .live.history {
      min-height: 274px;
    }
  }
</style>
