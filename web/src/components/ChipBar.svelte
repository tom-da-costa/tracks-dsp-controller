<script lang="ts">
  import { app } from "../lib/app.svelte";
  import { layoutScale } from "../lib/zoom";

  // A horizontally scrolling row of chips: sub-tabs (one selected) or toggles (several on).
  interface Item {
    key: string;
    label: string;
    sub?: string; // second line (a channel name)
    color?: string; // channel colour (lib/colors.ts), shown as a bar under the chip
    disabled?: boolean;
  }

  interface Props {
    items: Item[];
    /** Selected key (tabs) or keys (toggles). */
    selected: string | string[];
    onselect: (key: string) => void;
    label: string; // accessible name of the group
    centered?: boolean; // in the middle when the row is wider than its chips
  }

  let { items, selected, onselect, label, centered = false }: Props = $props();

  const toggles = $derived(Array.isArray(selected));
  let bar = $state<HTMLDivElement>();

  function isOn(key: string): boolean {
    return Array.isArray(selected) ? selected.includes(key) : selected === key;
  }

  // Keep the selected tab visible (on a phone the row is wider than the screen). Only the row
  // scrolls: scrollIntoView would also scroll the page to a row further down.
  $effect(() => {
    if (toggles || !bar) return;
    const key = selected as string;
    const chip = bar.querySelector<HTMLElement>(`[data-key="${CSS.escape(key)}"]`);
    if (!chip) return;
    const row = bar.getBoundingClientRect();
    const { left, right } = chip.getBoundingClientRect();
    const scale = layoutScale(row, bar.offsetWidth);
    if (left < row.left) bar.scrollLeft -= (row.left - left) * scale;
    else if (right > row.right) bar.scrollLeft += (right - row.right) * scale;
  });
</script>

<div
  class="chips"
  class:centered
  bind:this={bar}
  role={toggles ? "group" : "tablist"}
  aria-label={label}
>
  {#each items as item (item.key)}
    <button
      data-key={item.key}
      class:on={isOn(item.key)}
      class:two={item.sub !== undefined}
      class:ch={item.color !== undefined}
      class:ch-bar={item.color !== undefined}
      style:--ch={item.color}
      role={toggles ? undefined : "tab"}
      aria-selected={toggles ? undefined : isOn(item.key)}
      aria-pressed={toggles ? isOn(item.key) : undefined}
      disabled={item.disabled || app.screenLocked}
      onclick={() => onselect(item.key)}
    >
      <span>{item.label}</span>
      {#if item.sub !== undefined}<small>{item.sub || "—"}</small>{/if}
    </button>
  {/each}
</div>

<style>
  .chips {
    display: flex;
    gap: 6px;
    overflow: auto hidden;
    overscroll-behavior-x: contain;
    /* the scrollbar, if any, goes between the two */
    padding: 0 0 4px;
    margin-bottom: 6px;
  }
  /* Auto margins, not justify-content: when the row scrolls, its first chips stay reachable. */
  .centered > :first-child {
    margin-left: auto;
  }
  .centered > :last-child {
    margin-right: auto;
  }
  /* Touch screens: no scrollbar, the row is swiped. */
  @media not all and (hover: hover) and (pointer: fine) {
    .chips {
      scrollbar-width: none;
    }
    .chips::-webkit-scrollbar {
      display: none;
    }
  }
  button {
    flex: 0 0 auto;
    min-height: 36px;
    border-radius: 18px;
    display: grid;
    align-content: center;
    line-height: 1.1;
    white-space: nowrap;
  }
  button.two {
    min-height: 44px;
    border-radius: 12px;
    padding: 0 12px;
  }
  small {
    font-size: 0.7rem;
    color: var(--muted);
    max-width: 9ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .ch:not(.on) {
    border-color: color-mix(in srgb, var(--ch) 60%, var(--line));
  }
  .ch:not(.on) span,
  .ch:not(.on) small {
    color: var(--ch);
  }
  .on:disabled {
    opacity: 1; /* locked screen: the current choice stays readable */
  }
  .on {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--accent-text);
  }
  .on small {
    color: inherit;
    opacity: 0.75;
  }
</style>
