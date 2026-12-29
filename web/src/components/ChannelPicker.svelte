<script lang="ts">
  // Picks the channels a multi-channel view shows (Live, Params, All-in-one): a mini button with
  // the count of those shown, which opens a panel with shortcuts all / inputs / outputs, then one
  // toggle per channel. With `side`, only that side's channels are listed (a setting that exists
  // on inputs or outputs only). With `width`, the panel also sets the width of the strips (Live
  // and the Params strips share it); `children` go on top of it (All-in-one's settings), `options`
  // at its bottom (Live's).
  // The button floats over the top right corner of the view, so that the channels keep the whole
  // page; with `inline` it takes its place in a row instead (Params › Delay, EQ, GEQ).
  // Either way the parent is the positioning box (position: relative) and sets the panel's width.
  import type { Snippet } from "svelte";
  import { app } from "../lib/app.svelte";
  import { t } from "../lib/i18n/index.svelte";
  import { links } from "../lib/links.svelte";
  import type { ChannelSelection } from "../lib/selection.svelte";
  import { WIDTH_PERCENT, type StripWidth } from "../lib/stripwidth.svelte";

  interface Props {
    selection: ChannelSelection;
    side?: "inputs" | "outputs";
    /** The button takes its place in the parent's row instead of floating over the view. */
    inline?: boolean;
    /** Strip width set in the panel. */
    width?: StripWidth;
    /** Another choice, above the channels. */
    children?: Snippet;
    /** Other display options, at the bottom. */
    options?: Snippet;
  }

  let { selection, side, inline = false, width, children, options }: Props = $props();
  let open = $state(false);

  const prefix = $derived(side ? (`${side}.` as const) : "");
  const all = $derived(selection.entries.filter((c) => c.path.startsWith(prefix)));
  const allShown = $derived(all.every((c) => selection.isShown(c.path)));
  const locked = $derived(app.screenLocked); // the locked screen keeps the channels shown
  const count = $derived(all.filter((c) => selection.isShown(c.path)).length);
  $effect(() => {
    if (locked) open = false;
  });
</script>

<svelte:window onkeydown={(e) => open && e.key === "Escape" && (open = false)} />

<div class="wrap" class:inline class:open>
  <button
    class="tab"
    class:filtered={!allShown}
    aria-expanded={open}
    disabled={locked}
    title={t("picker.shown")}
    onclick={() => (open = !open)}
  >
    {count}/{all.length} {open ? "▴" : "▾"}
  </button>
  {#if open}
    <button class="scrim" aria-label={t("common.close")} tabindex="-1" onclick={() => (open = false)}></button>
<div class="panel">
  {#if children}
    {@render children()}
    <h3>{t("picker.shown")}</h3>
  {/if}
<div class="picker" role="group" aria-label={t("picker.shown")}>
  <button class="quick" class:on={allShown} disabled={locked} onclick={() => selection.showAll(prefix)}
    >{t("picker.all")}</button
  >
  {#if !side}
    <button
      class="quick"
      class:on={!allShown && selection.isOnly("inputs.")}
      disabled={locked}
      onclick={() => selection.only("inputs.")}>In</button
    >
    <button
      class="quick"
      class:on={!allShown && selection.isOnly("outputs.")}
      disabled={locked}
      onclick={() => selection.only("outputs.")}>Out</button
    >
  {/if}
  {#each all as c (c.path)}
    <button
      class="chan ch-bar"
      style:--ch={app.color(c.path)}
      class:on={selection.isShown(c.path)}
      aria-pressed={selection.isShown(c.path)}
      disabled={locked}
      title={`${links.slot(c.path)} ${links.name(c.path)}`}
      onclick={() => selection.toggle(c.path)}
    >
      <span>{links.shortSlot(c.path)}</span>
      <small>{links.name(c.path)}</small>
    </button>
  {/each}
</div>
  {#if width}
    <div class="width" role="group" aria-label={t("picker.width_group")}>
      <span class="label">{t("picker.width")} <span class="pct">{width.shown} %</span></span>
      <button
        class="fit"
        class:on={width.fit}
        aria-pressed={width.fit}
        title={t("picker.fit_title")}
        onclick={() => width.fitScreen()}>{t("picker.fit")}</button
      >
      <span class="break"></span>
      <button class="step" aria-label={t("picker.narrower")} onclick={() => width.nudge(-1)}>−</button>
      <input
        type="range"
        min={WIDTH_PERCENT.min}
        max={WIDTH_PERCENT.max}
        step={WIDTH_PERCENT.step}
        value={width.shown}
        aria-label={t("picker.width_group")}
        oninput={(e) => width.set(Number(e.currentTarget.value))}
      />
      <button class="step" aria-label={t("picker.wider")} onclick={() => width.nudge(1)}>+</button>
      <button
        class="step"
        aria-label={t("picker.default_width")}
        title={t("picker.default_width")}
        disabled={width.percent === null && !width.fit}
        onclick={() => width.reset()}>↺</button
      >
    </div>
  {/if}
  {@render options?.()}
</div>
  {/if}
</div>

<style>
  /* The whole width of the view, so that the panel never goes past its left edge (under the
     rail); the band itself lets clicks through to the strips. */
  .wrap {
    display: flex;
    justify-content: flex-end;
    position: absolute;
    z-index: 3;
    top: 4px;
    left: 4px;
    right: 4px;
    pointer-events: none;
  }
  .wrap.inline {
    display: contents;
  }
  .tab,
  .panel,
  .scrim {
    pointer-events: auto;
  }
  .tab {
    flex: none;
    position: relative;
    z-index: 3;
    min-height: 30px;
    padding: 0 8px;
    border-radius: 15px;
    font-size: 0.75rem;
    font-weight: 700;
    color: var(--text);
    background: color-mix(in srgb, var(--panel-2) 85%, transparent);
    box-shadow: 0 2px 8px #0008;
  }
  .inline .tab {
    min-height: 36px;
    border-radius: 18px;
    box-shadow: none;
  }
  .tab.filtered,
  .open .tab {
    border-color: var(--accent);
    color: var(--accent);
  }
  .panel {
    position: absolute;
    z-index: 3;
    top: calc(100% + 6px);
    right: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 8px;
    width: max-content;
    max-width: min(100%, 440px);
    max-height: calc(100dvh / var(--zoom) - 70px);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 8px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    box-shadow: 4px 4px 16px #0008;
  }
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 2;
    min-height: 0;
    padding: 0;
    border: none;
    border-radius: 0;
    background: #0004;
  }
  .panel h3,
  .panel :global(h3) {
    margin: 0;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--muted);
  }
  .panel :global(.chips) {
    flex-wrap: wrap;
    margin: 0;
    padding: 0;
  }
  .picker {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px;
  }
  .picker button {
    flex: 0 0 auto;
    min-height: 38px;
    padding: 0 8px;
    border-radius: 8px;
    line-height: 1.05;
  }
  .quick {
    font-weight: 600;
    font-size: 0.85rem;
  }
  .chan {
    display: grid;
    justify-items: center;
    min-width: 42px;
    color: var(--muted);
  }
  .chan span {
    font-weight: 700;
    font-size: 0.85rem;
  }
  .chan small {
    max-width: 7ch;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 0.65rem;
  }
  .picker .chan:not(.on) {
    border-color: color-mix(in srgb, var(--ch) 60%, var(--line));
  }
  .picker .chan:not(.on) span,
  .picker .chan:not(.on) small {
    color: var(--ch);
  }
  .panel .on {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--accent-text);
  }
  .width {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    padding-top: 8px;
    border-top: 1px solid var(--line);
  }
  .width .label {
    flex: 1;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--muted);
  }
  .width .break {
    flex: 0 0 100%; /* − slider + ↺ on their own line: the slider gets the width */
  }
  .width button {
    padding: 0 8px;
    border-radius: 8px;
  }
  .width .fit {
    min-height: 32px;
    font-size: 0.8rem;
    font-weight: 600;
  }
  .width .pct {
    margin-left: 4px;
    color: var(--text);
    font-variant-numeric: tabular-nums;
  }
  .width input {
    flex: 1;
    width: 0; /* no intrinsic width: the row fits the panel */
    min-width: 60px;
    accent-color: var(--accent);
  }
  .width .step {
    min-width: 38px;
    min-height: 38px;
    padding: 0;
    font-size: 1.05rem;
  }
</style>
