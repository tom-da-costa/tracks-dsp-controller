<script lang="ts">
  // Graduations beside the track of a slider or fader: below it, or at its right when vertical.
  // Placed in the track; the numbers start past the knob, `--knob` px from the track's middle.
  import type { Tick } from "../lib/ticks";

  interface Props {
    ticks: Tick[];
    vertical?: boolean;
    numbers?: boolean;
  }

  let { ticks, vertical = false, numbers = true }: Props = $props();
</script>

<div class="ticks" class:vertical aria-hidden="true">
  {#each ticks as { value, pos, major, text } (value)}
    <i class:major style={vertical ? `bottom: ${pos * 100}%` : `left: ${pos * 100}%`}></i>
    {#if numbers && text}
      <span style={vertical ? `bottom: ${pos * 100}%` : `left: ${pos * 100}%`}>{text}</span>
    {/if}
  {/each}
</div>

<style>
  .ticks {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }
  i {
    position: absolute;
    top: 9px;
    width: 1px;
    height: 4px;
    margin-left: -0.5px;
    background: var(--muted);
    opacity: 0.5;
  }
  i.major {
    height: 7px;
    opacity: 1;
  }
  span {
    position: absolute;
    top: calc(50% + var(--knob));
    transform: translateX(-50%);
    color: var(--muted);
    font-size: 0.6rem;
    font-variant-numeric: tabular-nums;
    line-height: 1;
    white-space: nowrap;
  }
  .vertical i {
    top: auto;
    left: 9px;
    width: 4px;
    height: 1px;
    margin: 0 0 -0.5px;
  }
  .vertical i.major {
    width: 7px;
  }
  .vertical span {
    top: auto;
    left: calc(50% + var(--knob));
    transform: translateY(50%);
  }
</style>
