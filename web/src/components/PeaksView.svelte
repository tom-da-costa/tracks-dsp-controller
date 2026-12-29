<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Peaks" tab: what happened during the show, one card per channel (ChannelCounters), over a
  // sliding period, whose length is set here or in Settings, and since the last reset. Counted by
  // the server (state/counters.py): every client sees the same numbers, and a reset is for everyone.
  import { app } from "../lib/app.svelte";
  import { links } from "../lib/links.svelte";
  import ChannelCounters from "./ChannelCounters.svelte";
  import PeriodSelect from "./PeriodSelect.svelte";

  const paths = $derived(
    (["inputs", "outputs"] as const)
      .flatMap((side) => (app.counters?.[side] ?? []).map((_, i) => `${side}.${i}`))
      .filter((path) => links.isShown(path)),
  );

  function resetAll() {
    if (confirm(t("peaks.reset_confirm"))) void app.resetCounters();
  }
</script>

<div class="peaks">
  <div class="head">
    <h2>{t("peaks.title")}</h2>
    <PeriodSelect />
    <button disabled={!app.canSetCounters || paths.length === 0} onclick={resetAll}
      >{t("peaks.reset_all")}</button
    >
  </div>
  {#if paths.length === 0}
    <p class="muted">{t("loud.no_data")}</p>
  {:else}
    <div class="cards">
      {#each paths as path (path)}
        <section class="card"><ChannelCounters {path} named /></section>
      {/each}
    </div>
  {/if}
  <p class="muted note">{t("peaks.note")}</p>
</div>

<style>
  .peaks {
    max-width: 1500px;
    margin: 0 auto;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 20px;
    margin-bottom: 10px;
  }
  h2 {
    margin: 0;
  }
  .head > button {
    margin-left: auto;
  }
  .cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(600px, 100%), 1fr));
    gap: 10px;
  }
  .card {
    min-width: 0;
    padding: 10px;
  }
  .note {
    margin: 10px 0 0;
    font-size: 0.8rem;
  }
</style>
