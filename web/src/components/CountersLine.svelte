<script lang="ts">
  import { i18n, t, tn } from "../lib/i18n/index.svelte";
  // Channel page, under the meter: what the channel did since the last reset (highest level, clips,
  // time spent limiting and compressing), and the button that starts it again. The Peaks tab
  // (PeaksView) shows every channel.
  import { app } from "../lib/app.svelte";
  import { formatDuration, formatTime } from "../lib/counters";
  import { links } from "../lib/links.svelte";
  import { formatDb } from "../lib/scale";

  let { path }: { path: string } = $props();

  const c = $derived(links.counters(path));
</script>

{#if c}
  <div class="line">
    <span class="muted">
      {c.by === null
        ? t("peaks.since", { time: formatTime(c.since, i18n.html) })
        : t("peaks.since_by", { time: formatTime(c.since, i18n.html), name: c.by })}
    </span>
    <span>max {formatDb(c.peak_db)} dBu</span>
    <span class:clipped={c.clips > 0}
      >{tn("peaks.clips_n", c.clips)}{c.clips ? ` (${formatDuration(c.clip_s)})` : ""}</span
    >
    {#if c.comp_s !== null}<span>CMP {formatDuration(c.comp_s)}</span>{/if}
    {#if c.limit_s !== null}<span>LIM {formatDuration(c.limit_s)}</span>{/if}
    <button
      disabled={!app.canResetCounters}
      title={t("peaks.reset_title")}
      onclick={() => app.resetCounters(links.members(path))}>{t("common.reset")}</button
    >
  </div>
{/if}

<style>
  .line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 14px;
    font-size: 0.85rem;
    font-variant-numeric: tabular-nums;
  }
  .clipped {
    color: var(--danger);
    font-weight: 700;
  }
  button {
    min-height: 36px;
    margin-left: auto;
    font-size: 0.85rem;
  }
</style>
