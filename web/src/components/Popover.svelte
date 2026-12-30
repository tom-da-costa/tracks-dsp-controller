<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // A button that opens a small panel under it, over the page (channel page: the name, "Compare
  // with"). Closed by a tap outside, by Escape, and by the screen lock.
  import type { Snippet } from "svelte";
  import { app } from "../lib/app.svelte";

  interface Props {
    title?: string;
    /** The panel's right edge is under the button's, instead of the left ones. */
    right?: boolean;
    button: Snippet;
    children: Snippet;
  }

  let { title, right = false, button, children }: Props = $props();
  let open = $state(false);
  $effect(() => {
    if (app.screenLocked) open = false;
  });
</script>

<svelte:window onkeydown={(e) => open && e.key === "Escape" && (open = false)} />

<div class="wrap" class:right>
  <button class="opener" {title} aria-expanded={open} disabled={app.screenLocked} onclick={() => (open = !open)}
    >{@render button()}</button
  >
  {#if open}
    <button class="scrim" aria-label={t("common.close")} tabindex="-1" onclick={() => (open = false)}></button>
    <div class="panel">{@render children()}</div>
  {/if}
</div>

<style>
  .wrap {
    position: relative;
    min-width: 0;
  }
  .opener:disabled {
    opacity: 1; /* locked screen: a channel's name stays readable */
  }
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 5;
    min-height: 0;
    padding: 0;
    border: none;
    border-radius: 0;
    background: #0004;
  }
  .panel {
    position: absolute;
    z-index: 6;
    top: calc(100% + 6px);
    left: 0;
    width: max-content;
    max-width: 700px;
    padding: 12px;
    border: var(--box-line) solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    box-shadow: 0 6px 24px #000a;
  }
  .right .panel {
    left: auto;
    right: 0;
  }
</style>
