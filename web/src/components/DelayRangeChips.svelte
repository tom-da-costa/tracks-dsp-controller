<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // End of the delay sliders: Auto, a few short ranges, or the DSP's maximum.
  import { app } from "../lib/app.svelte";
  import { DELAY_RANGES, delayRange, parseRange } from "../lib/delayrange.svelte";
  import ChipBar from "./ChipBar.svelte";

  const maxMs = $derived(app.hello?.profile.delay_max_ms ?? 680);
  const items = $derived([
    { key: "auto", label: t("delay.auto") },
    ...DELAY_RANGES.filter((ms) => ms < maxMs).map((ms) => ({ key: String(ms), label: `${ms} ms` })),
    { key: "max", label: `${Math.round(maxMs)} ms` },
  ]);
</script>

<div class="range">
  <span class="muted">{t("delay.range")}</span>
  <ChipBar
    {items}
    selected={String(delayRange.choice)}
    onselect={(key) => delayRange.set(parseRange(key))}
    label={t("delay.range")}
  />
</div>

<style>
  .range {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    gap: 8px;
    font-size: 0.8rem;
  }
  .range :global(.chips) {
    padding: 0;
  }
  .range :global(.chips button) {
    min-height: 32px;
    padding: 0 10px;
    font-size: 0.8rem;
  }
</style>
