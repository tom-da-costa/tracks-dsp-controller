<script lang="ts">
  import { i18n, t } from "../lib/i18n/index.svelte";
  // "Peaks" tab: what happened during the show, one row per channel, since the last reset: highest
  // level, clips, time spent compressing and limiting (in all, and the longest at a stretch). Counted by the server (state/counters.py),
  // so every client sees the same numbers, and a reset is for everyone.
  import { app } from "../lib/app.svelte";
  import { formatDuration, formatTime } from "../lib/counters";
  import { links } from "../lib/links.svelte";
  import { nav } from "../lib/nav.svelte";
  import { formatDb } from "../lib/scale";
  import type { ChannelCounters } from "../lib/types";

  const rows = $derived(
    (["inputs", "outputs"] as const)
      .flatMap((side) => (app.counters?.[side] ?? []).map((_, i) => `${side}.${i}`))
      .filter((path) => links.isShown(path))
      .flatMap((path) => {
        const c = links.counters(path);
        return c ? [{ path, c }] : [];
      }),
  );
  /** Every channel counts since the same moment: said once, above the table. */
  const common = $derived.by(() => {
    const first = rows[0]?.c;
    return first && rows.every(({ c }) => c.since === first.since) ? first : null;
  });

  const time = (at: number) => formatTime(at, i18n.html);
  function since(c: ChannelCounters): string {
    return c.by === null
      ? t("peaks.since", { time: time(c.since) })
      : t("peaks.since_by", { time: time(c.since), name: c.by });
  }

  function resetAll() {
    if (confirm(t("peaks.reset_confirm"))) void app.resetCounters();
  }
</script>

{#snippet longest(seconds: number | null)}
  {#if seconds}
    <small title={t("peaks.longest_title")}
      >{t("peaks.longest", { time: formatDuration(seconds) })}</small
    >
  {/if}
{/snippet}

<div class="peaks card">
  <div class="head">
    <h2>{t("peaks.title")}</h2>
    {#if common}<span class="muted">{since(common)}</span>{/if}
    <button disabled={!app.canResetCounters || rows.length === 0} onclick={resetAll}
      >{t("peaks.reset_all")}</button
    >
  </div>

  {#if rows.length === 0}
    <p class="muted">{t("loud.no_data")}</p>
  {:else}
    <table>
      <thead>
        <tr>
          <th scope="col">{t("channel.channel")}</th>
          <th scope="col">Max<small>dBu</small></th>
          <th scope="col" title={t("meter.clip")}>CLIP</th>
          <th scope="col" title={t("meter.compressor")}>CMP</th>
          <th scope="col" title={t("meter.limiter")}>LIM</th>
          <td></td>
        </tr>
      </thead>
      <tbody>
        {#each rows as { path, c } (path)}
          <tr style:--ch={app.color(path)}>
            <th scope="row">
              <button class="name" onclick={() => nav.open(path)} title={t("common.open_channel")}>
                <span class="slot">{links.slot(path)}{links.mark(path)}</span>
                <strong>{links.name(path)}</strong>
              </button>
            </th>
            <td>
              {formatDb(c.peak_db)}
              {#if c.peak_at !== null}<small>{time(c.peak_at)}</small>{/if}
            </td>
            <td class:clipped={c.clips > 0}>
              {c.clips}
              {#if c.clip_at !== null}
                <small>{formatDuration(c.clip_s)}</small>
                {@render longest(c.clip_max_s)}
                <small title={t("peaks.last_clip")}>{time(c.clip_at)}</small>
              {/if}
            </td>
            <td class="time"
              >{c.comp_s === null ? "" : formatDuration(c.comp_s)}{@render longest(c.comp_max_s)}</td
            >
            <td class="time"
              >{c.limit_s === null ? "" : formatDuration(c.limit_s)}{@render longest(c.limit_max_s)}</td
            >
            <td class="action">
              <button
                class="reset"
                disabled={!app.canResetCounters}
                aria-label={`${t("common.reset")} ${links.slot(path)}`}
                title={t("peaks.reset_title")}
                onclick={() => app.resetCounters(links.members(path))}>↺</button
              >
            </td>
          </tr>
          {#if !common}
            <tr class="since"><td colspan="6">{since(c)}</td></tr>
          {/if}
        {/each}
      </tbody>
    </table>
  {/if}
  <p class="muted note">{t("peaks.note")}</p>
</div>

<style>
  .peaks {
    max-width: 900px;
    margin: 0 auto;
    container-type: inline-size;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
    margin-bottom: 8px;
  }
  h2 {
    margin: 0;
  }
  .head button {
    margin-left: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  th,
  td {
    padding: 4px 8px;
    border-top: 1px solid var(--line);
    text-align: right;
    vertical-align: middle;
  }
  thead th,
  thead td {
    border-top: none;
    color: var(--muted);
    font-size: 0.8rem;
    font-weight: 600;
    vertical-align: bottom;
  }
  th:first-child {
    padding-left: 0;
    text-align: left;
    font-weight: 400;
  }
  small {
    display: block;
    color: var(--muted);
    font-size: 0.72rem;
    font-weight: 400;
  }
  .name {
    display: grid;
    min-height: 40px;
    max-width: 100%;
    padding: 2px 8px;
    border: 2px solid var(--ch);
    color: var(--ch);
    line-height: 1.15;
    text-align: left;
  }
  .name span,
  .name strong {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .slot {
    font-size: 0.7rem;
  }
  .clipped {
    color: var(--danger);
    font-weight: 700;
  }
  .since td {
    padding: 0 0 4px;
    border-top: none;
    color: var(--muted);
    font-size: 0.72rem;
    text-align: left;
  }
  .action {
    width: 1px; /* no wider than the button */
    padding-right: 0;
  }
  .reset {
    width: 40px;
    min-height: 40px;
    padding: 0;
    font-size: 1.1rem;
  }
  .note {
    margin: 10px 0 0;
    font-size: 0.8rem;
  }
  @container (width < 480px) {
    table {
      table-layout: fixed;
      font-size: 0.85rem;
    }
    th,
    td {
      padding-inline: 2px;
    }
    th:first-child {
      width: 24%;
    }
    th:nth-child(2) {
      width: 44px; /* "+24.0" */
    }
    /* "12 min" fits its column */
    .time,
    td small {
      font-size: 0.66rem;
    }
    .name {
      width: 100%;
      padding-inline: 5px;
    }
    .action {
      width: 36px;
    }
    .reset {
      width: 34px;
    }
  }
</style>
