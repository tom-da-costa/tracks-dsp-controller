<script lang="ts">
  // The routing as a grid, above the cables of Matrix.svelte: one row per input, one column per
  // output, a tap on a cell connects or disconnects. It keeps no state of its own: the cables and
  // the grid show the same `matrix` and change it with the same `onroute`.
  import { t } from "../lib/i18n/index.svelte";
  import { app } from "../lib/app.svelte";
  import { slotLabel } from "../lib/nav.svelte";
  import type { DeviceState } from "../lib/types";

  interface Props {
    device: Pick<DeviceState, "inputs" | "outputs">;
    /** Per output, one boolean per input. */
    matrix: boolean[][];
    editable: boolean;
    /** Room for the inputs' names on both sides and for horizontal output names. */
    wide: boolean;
    /** "InA to SubL". */
    label: (input: number, output: number) => string;
    onroute: (input: number, output: number, on: boolean) => void;
  }

  let { device, matrix, editable, wide, label, onroute }: Props = $props();

  /** The cell under the mouse or focused: its input and output light up. */
  let at = $state<{ input: number; output: number } | null>(null);
</script>

{#snippet inputHead(input: number, right: boolean)}
  <th
    scope={right ? undefined : "row"}
    aria-hidden={right || undefined}
    class="input"
    class:right
    class:lit={at?.input === input}
    style:--ch={app.color(`inputs.${input}`)}
  >
    <span class="slot">{slotLabel(`inputs.${input}`)}</span>
    <strong>{device.inputs[input]?.name || "—"}</strong>
  </th>
{/snippet}

<table class:wide aria-label={t("matrix.grid")}>
  <thead>
    <tr>
      <td class="corner"></td>
      {#each device.outputs as output, o (o)}
        <th scope="col" class="output" class:lit={at?.output === o} style:--ch={app.color(`outputs.${o}`)}>
          {#if wide}<span class="slot">{slotLabel(`outputs.${o}`)}</span>{/if}
          <strong>{output.name || "—"}</strong>
          {#if !wide}<span class="slot">{o + 1}</span>{/if}
        </th>
      {/each}
      {#if wide}<td class="corner"></td>{/if}
    </tr>
  </thead>
  <tbody>
    {#each device.inputs as _, i (i)}
      <tr>
        {@render inputHead(i, false)}
        {#each device.outputs as _, o (o)}
          {@const on = !!matrix[o]?.[i]}
          <td>
            <button
              class:on
              style:--ch={app.color(`inputs.${i}`)}
              aria-pressed={on}
              aria-label={label(i, o)}
              title={label(i, o)}
              disabled={!editable}
              onclick={() => onroute(i, o, !on)}
              onpointerenter={(e) => e.pointerType === "mouse" && (at = { input: i, output: o })}
              onpointerleave={() => (at = null)}
              onfocus={() => (at = { input: i, output: o })}
              onblur={() => (at = null)}>{on ? "✓" : ""}</button
            >
          </td>
        {/each}
        {#if wide}{@render inputHead(i, true)}{/if}
      </tr>
    {/each}
  </tbody>
</table>

<style>
  table {
    width: 100%;
    table-layout: fixed;
    border-collapse: separate;
    border-spacing: 3px;
  }
  td,
  th {
    padding: 0;
    font-weight: 400;
  }
  .corner {
    width: 50px;
  }
  .wide .corner {
    width: 100px;
  }
  th {
    color: var(--ch);
    line-height: 1.15;
    border-radius: 6px;
  }
  .lit {
    background: color-mix(in srgb, var(--ch) 22%, transparent);
  }
  .slot,
  strong {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .slot {
    font-size: 0.7rem;
  }
  strong {
    font-size: 0.8rem;
  }
  .wide .input strong {
    font-size: 0.9rem;
  }
  .input {
    padding-right: 4px;
    text-align: left;
  }
  .wide .input {
    padding: 0 6px;
    text-align: right;
  }
  .wide .input.right {
    text-align: left;
  }
  .output {
    padding: 3px 0;
    vertical-align: bottom;
    text-align: center;
  }
  /* Narrow columns: the names of the outputs read upwards, above their number. */
  table:not(.wide) .output strong {
    max-height: 100px;
    margin: 0 auto;
    writing-mode: vertical-rl;
    transform: rotate(180deg);
  }
  button {
    display: block;
    width: 100%;
    min-height: var(--tap);
    padding: 0;
    border: var(--box-line) solid color-mix(in srgb, var(--ch) 45%, var(--line));
    border-radius: 6px;
    color: #000;
    font-weight: 700;
  }
  .on {
    border-color: var(--ch);
    background: var(--ch);
  }
  button:disabled {
    opacity: 1; /* the routing stays readable in read-only */
    cursor: default;
  }
</style>
