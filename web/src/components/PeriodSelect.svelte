<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // The length of the sliding period of the counters (Settings and the Peaks tab): kept by the
  // server, for every client of this DSP.
  import { app } from "../lib/app.svelte";
  import { windowLabel, WINDOWS_S } from "../lib/counters";

  const current = $derived(app.settings?.counters_window_s ?? 600);
  // Another client may have set a length that is not offered here.
  const lengths = $derived([...new Set([...WINDOWS_S, current])].sort((a, b) => a - b));

  async function pick(select: HTMLSelectElement) {
    // Refused: back to the server's value.
    if (!(await app.setCountersWindow(Number(select.value)))) select.value = String(current);
  }
</script>

<label>
  <span>{t("peaks.window")}</span>
  <select
    value={String(current)}
    disabled={!app.canSetCounters || app.noDsp}
    onchange={(e) => pick(e.currentTarget)}
  >
    {#each lengths as seconds (seconds)}
      <option value={String(seconds)}>{windowLabel(seconds)}</option>
    {/each}
  </select>
</label>

<style>
  label {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
  }
  select {
    width: auto;
  }
</style>
