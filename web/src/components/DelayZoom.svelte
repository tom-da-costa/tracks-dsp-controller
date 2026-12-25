<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Where the delay sliders end, set like a zoom at the end of the slider: − for a shorter range
  // (finer), + for a longer one, or Auto (lib/delayrange).
  import { app } from "../lib/app.svelte";
  import { delayRange, delayRanges, nextRange } from "../lib/delayrange.svelte";

  interface Props {
    /** End in force, in ms. */
    end: number;
    /** That end in words ("10 ms", "3.4 m"). */
    text: string;
  }

  let { end, text }: Props = $props();

  const maxMs = $derived(app.hello?.profile.delay_max_ms ?? 680);
  const ranges = $derived(delayRanges(maxMs));
  const auto = $derived(delayRange.choice === "auto");
</script>

<div class="zoom" role="group" aria-label={t("delay.range")} title={t("delay.range")}>
  <button
    class="shorter"
    disabled={end <= ranges[0]!}
    aria-label={t("delay.shorter")}
    title={t("delay.shorter")}
    onclick={() => delayRange.set(nextRange(end, -1, maxMs))}>−</button
  >
  <output>{text}</output>
  <button
    class="longer"
    disabled={end >= maxMs}
    aria-label={t("delay.longer")}
    title={t("delay.longer")}
    onclick={() => delayRange.set(nextRange(end, 1, maxMs))}>+</button
  >
  <button
    class="auto"
    class:on={auto}
    aria-pressed={auto}
    title={t("delay.auto_title")}
    onclick={() => delayRange.set(auto ? nextRange(end, 0, maxMs) : "auto")}>{t("delay.auto")}</button
  >
</div>

<style>
  .zoom {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  button {
    min-height: 32px;
    min-width: 36px;
    padding: 0 8px;
    color: var(--text);
    font-size: 0.8rem;
  }
  .shorter,
  .longer {
    padding: 0;
    font-size: 1.1rem;
  }
  output {
    min-width: 52px;
    text-align: center;
    color: var(--text);
    font-size: 0.8rem;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .auto {
    margin-left: 4px;
  }
  .auto.on {
    border-color: var(--accent);
    color: var(--accent);
  }
</style>
