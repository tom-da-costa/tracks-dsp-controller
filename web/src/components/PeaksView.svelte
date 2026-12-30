<script lang="ts">
  import { i18n, t, type TextKey } from "../lib/i18n/index.svelte";
  // "Peaks" tab: what happened during the show, every channel at a glance in one table, over the
  // sliding period or since the last reset. A tap on a channel unfolds both periods in full
  // (ChannelCounters). Counted by the server (state/counters.py): every client sees the same
  // numbers, and a reset is for everyone.
  import { app } from "../lib/app.svelte";
  import { formatPercent, formatTime, shortDuration, stayedOn } from "../lib/counters";
  import { links } from "../lib/links.svelte";
  import { peaksView, type Period } from "../lib/peaksview.svelte";
  import { COMP_COLOR, formatDb, LIMIT_COLOR } from "../lib/scale";
  import type { Activity } from "../lib/types";
  import ChannelCounters from "./ChannelCounters.svelte";
  import PeriodSelect from "./PeriodSelect.svelte";

  const PERIODS: [Period, TextKey][] = [
    ["recent", "peaks.sliding"],
    ["reset", "peaks.since_reset"],
  ];

  const channels = $derived(
    (["inputs", "outputs"] as const)
      .flatMap((side) => (app.counters?.[side] ?? []).map((_, i) => `${side}.${i}`))
      .filter((path) => links.isShown(path))
      .flatMap((path) => {
        const c = links.counters(path);
        return c ? [{ path, c, of: peaksView.period === "recent" ? c.recent : c }] : [];
      }),
  );
  /** Since when, if it is the same for every channel. */
  const since = $derived.by(() => {
    const first = channels[0]?.c;
    if (!first) return "";
    if (channels.some(({ c }) => c.since !== first.since)) return t("peaks.mixed");
    const time = formatTime(first.since, i18n.html);
    return first.by === null
      ? t("peaks.since", { time })
      : t("peaks.since_by", { time, name: first.by });
  });

  function resetAll() {
    if (confirm(t("peaks.reset_confirm"))) void app.resetCounters();
  }
</script>

<!-- The more it stayed on (over two seconds at a stretch), the stronger the colour. A compressor that
     only flickers is fine: it stays faint; a clip or the limiter never is. -->
{#snippet cell(activity: Activity | null, color: string, faintest = 20)}
  <td
    class="cell"
    class:on={!!activity?.count}
    style:--c={color}
    style:--tint={`${Math.round((activity && stayedOn(activity) ? Math.max(faintest, 15) : faintest) + (activity?.held_percent ?? 0) * 0.35)}%`}
  >
    {#if activity?.count}
      <strong>{formatPercent(activity)}</strong>
      <small
        ><span title={t("peaks.count_title")}>{activity.count}×</span><i> · </i><span
          class:stayed={stayedOn(activity)}
          title={t("peaks.longest_title")}>max {shortDuration(activity.longest_s)}</span
        ></small
      >
    {:else if activity}
      <span class="none">{formatPercent(activity)}</span>
    {/if}
  </td>
{/snippet}

<div class="peaks">
  <div class="bar">
    <div class="switch" role="group" aria-label={t("tab.peaks")}>
      {#each PERIODS as [period, label] (period)}
        <button
          class:on={peaksView.period === period}
          aria-pressed={peaksView.period === period}
          onclick={() => peaksView.setPeriod(period)}>{t(label)}</button
        >
      {/each}
    </div>
    <!-- What belongs to the period shown: its length, or its reset. -->
    {#if peaksView.period === "recent"}
      <PeriodSelect bare />
    {:else}
      <span class="muted since">{since}</span>
      <button
        disabled={!app.canSetCounters || channels.length === 0}
        title={t("peaks.reset_all")}
        aria-label={t("peaks.reset_all")}
        onclick={resetAll}>↺ {t("picker.all")}</button
      >
    {/if}
  </div>

  {#if channels.length === 0}
    <p class="muted">{t("loud.no_data")}</p>
  {:else}
    <table>
      <thead>
        <tr>
          <th scope="col">{t("channel.channel")}</th>
          <th scope="col">dBu max</th>
          <th scope="col" title={t("meter.clip")}>CLIP</th>
          <th scope="col" title={t("meter.compressor")}>CMP</th>
          <th scope="col" title={t("meter.limiter")}>LIM</th>
        </tr>
      </thead>
      <tbody>
        {#each channels as { path, of } (path)}
          {@const open = peaksView.open === path}
          <!-- The keyboard goes through the button of the name, whose click bubbles up here. -->
          <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
          <tr class="channel" class:open style:--ch={app.color(path)} onclick={() => peaksView.toggle(path)}>
            <th scope="row">
              <button class="name" aria-expanded={open}>
                <span class="slot">{links.slot(path)}{links.mark(path)}</span>
                <strong>{links.name(path)}</strong>
              </button>
            </th>
            <td>{formatDb(of.peak_db)}</td>
            {@render cell(of.clip, "var(--danger)")}
            {@render cell(of.comp, COMP_COLOR, 6)}
            {@render cell(of.limit, LIMIT_COLOR)}
          </tr>
          {#if open}
            <tr class="details" {@attach (row) => row.scrollIntoView({ block: "nearest" })}><td colspan="5"><ChannelCounters {path} open /></td></tr>
          {/if}
        {/each}
      </tbody>
    </table>
    <p class="muted legend">{t("peaks.legend")}</p>
  {/if}
</div>

<style>
  .peaks {
    max-width: 900px;
    margin: 0 auto;
  }
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
    margin-bottom: 6px;
  }
  .switch {
    display: flex;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    overflow: hidden;
  }
  .switch button {
    min-height: 40px;
    padding: 0 12px;
    border: none;
    border-radius: 0;
    font-size: 0.85rem;
  }
  .switch .on {
    background: var(--accent);
    color: var(--accent-text);
    font-weight: 600;
  }
  .bar > button {
    min-height: 40px;
    margin-left: auto;
    font-size: 0.85rem;
  }
  .since {
    order: 1; /* under the buttons on a phone */
    font-size: 0.85rem;
  }
  table {
    width: 100%;
    table-layout: fixed;
    border-collapse: separate;
    border-spacing: 0 3px;
    font-variant-numeric: tabular-nums;
  }
  thead th {
    padding: 0 2px;
    color: var(--muted);
    font-size: 0.72rem;
    font-weight: 600;
  }
  th:first-child {
    width: 27%;
    text-align: left;
  }
  th:nth-child(2) {
    width: 15%;
  }
  td {
    height: 40px;
    padding: 0 2px;
    text-align: center;
    line-height: 1.15;
  }
  .channel {
    cursor: pointer;
  }
  .channel > * {
    background: var(--panel);
  }
  .channel.open > * {
    background: var(--panel-2);
  }
  .channel > th {
    padding: 0;
    border-left: 4px solid var(--ch);
    border-radius: 6px 0 0 6px;
  }
  .name {
    display: grid;
    width: 100%;
    min-height: 40px;
    padding: 0 4px 0 6px;
    border: none;
    background: none;
    color: var(--ch);
    line-height: 1.15;
    text-align: left;
    align-content: center;
  }
  .name > * {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .slot {
    font-size: 0.68rem;
  }
  .cell > * {
    display: block;
  }
  .cell small {
    overflow: hidden;
    color: var(--text);
    font-size: 0.68rem;
    white-space: nowrap;
  }
  .cell i {
    margin: 0 0.3em;
    font-style: normal;
  }
  .stayed {
    font-weight: 700;
  }
  /* What happened stands out; what did not fades. */
  .channel .cell.on {
    background: color-mix(in srgb, var(--c) var(--tint), var(--panel));
  }
  .none {
    color: var(--muted);
    opacity: 0.6;
  }
  .details td {
    height: auto;
    padding: 6px 4px 14px;
    text-align: left;
  }
  .legend {
    margin: 6px 0 0;
    font-size: 0.78rem;
  }
  @media (max-width: 480px) {
    .bar {
      gap: 6px;
    }
    .switch button {
      padding: 0 8px;
      font-size: 0.8rem;
    }
    .bar > button {
      padding: 0 10px;
    }
    /* The count, then the longest: one under the other. */
    .cell small {
      font-size: 0.6rem;
      line-height: 1.15;
      letter-spacing: -0.03em;
    }
    .cell small span {
      display: block;
      font-weight: 400; /* "max 12m15" just fits */
    }
    .cell i {
      display: none;
    }
    td {
      font-size: 0.85rem;
    }
  }
</style>
