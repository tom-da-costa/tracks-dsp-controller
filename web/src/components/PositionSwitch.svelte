<script lang="ts">
  import { app } from "../lib/app.svelte";

  // A square switch with one position per item, side by side: the thumb slides to the chosen
  // one. Radio buttons underneath, for the keyboard (arrows) and screen readers.
  interface Props {
    items: { key: string; label: string }[];
    selected: string;
    onselect: (key: string) => void;
    label: string; // accessible name of the group
  }

  let { items, selected, onselect, label }: Props = $props();

  const name = $props.id();
  const position = $derived(items.findIndex((item) => item.key === selected));
</script>

<div
  class="position-switch"
  class:locked={app.screenLocked}
  role="radiogroup"
  aria-label={label}
  style:--count={items.length}
  style:--position={position}
>
  <span class="thumb" aria-hidden="true"></span>
  {#each items as item (item.key)}
    <label class:on={item.key === selected}>
      <input
        type="radio"
        {name}
        value={item.key}
        checked={item.key === selected}
        disabled={app.screenLocked}
        onchange={() => onselect(item.key)}
      />
      {item.label}
    </label>
  {/each}
</div>

<style>
  .position-switch {
    position: relative;
    display: inline-grid;
    grid-template-columns: repeat(var(--count), minmax(var(--tap), 1fr));
    min-height: var(--tap);
    padding: 3px;
    border: var(--box-line) solid var(--line);
    border-radius: 3px;
    background: var(--bg);
    box-shadow: inset 0 1px 4px #0008;
  }
  .thumb {
    position: absolute;
    top: 3px;
    bottom: 3px;
    left: 3px;
    width: calc((100% - 6px) / var(--count));
    border-radius: 2px;
    background: var(--accent);
    transform: translateX(calc(var(--position) * 100%));
    transition: transform 0.15s ease;
  }
  label {
    position: relative; /* above the thumb */
    display: grid;
    place-items: center;
    padding: 0 14px;
    border-radius: 2px;
    color: var(--muted);
    font-weight: 600;
    white-space: nowrap;
    cursor: pointer;
    touch-action: manipulation;
    user-select: none;
    -webkit-user-select: none;
    transition: color 0.15s;
  }
  label.on {
    color: var(--accent-text);
  }
  label:not(.on):hover {
    color: var(--text);
  }
  label:has(:focus-visible) {
    outline: 2px solid var(--text);
    outline-offset: -2px;
  }
  .locked label {
    cursor: not-allowed;
  }
  .locked label:not(.on) {
    opacity: 0.45;
  }
  input {
    position: absolute;
    inset: 0;
    margin: 0;
    opacity: 0;
    cursor: inherit;
  }
  /* A phone: the longest label (Russian) still fits in a third of the width. */
  @media (max-width: 480px) {
    label {
      padding: 0 5px;
      font-size: 0.93rem;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .thumb,
    label {
      transition: none;
    }
  }
</style>
