<script lang="ts">
  import { i18n, t } from "../lib/i18n/index.svelte";
  // What one channel did (issue #68): its highest level, then how many times and how long CLIP,
  // CMP and LIM were on, over the sliding period and since the last reset. On the
  // channel page and, with `open`, unfolded under a channel of the Peaks tab.
  import { app } from "../lib/app.svelte";
  import {
    formatHeld,
    formatPercent,
    formatTime,
    HELD_S,
    shortDuration,
    windowLabel,
  } from "../lib/counters";
  import { links } from "../lib/links.svelte";
  import { nav } from "../lib/nav.svelte";
  import { COMP_COLOR, formatDb, LIMIT_COLOR } from "../lib/scale";
  import type { Activity, ActivitySinceReset, PeriodCounters } from "../lib/types";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
    /** With a button that opens the channel's page. */
    open?: boolean;
    /** Without its buttons (channel page of a large screen: Reset is beside the title). */
    bare?: boolean;
  }

  let { path, open = false, bare = false }: Props = $props();

  const c = $derived(links.counters(path));
  const time = (at: number) => formatTime(at, i18n.html);

  interface Row {
    label: string;
    title: string;
    color: string;
    activity: Activity | ActivitySinceReset;
  }

  function rows(of: PeriodCounters): Row[] {
    const all = [
      { label: "CLIP", title: t("meter.clip"), color: "var(--danger)", activity: of.clip },
      { label: "CMP", title: t("meter.compressor"), color: COMP_COLOR, activity: of.comp },
      { label: "LIM", title: t("meter.limiter"), color: LIMIT_COLOR, activity: of.limit },
    ];
    return all.flatMap(({ activity, ...row }) => (activity ? [{ ...row, activity }] : []));
  }
</script>

{#snippet period(caption: string, of: PeriodCounters, last: boolean)}
  <table>
    <caption>
      {caption}
      {#if of.peak_at !== null}
        <br />max {formatDb(of.peak_db)} dBu, {time(of.peak_at)} · {t("peaks.sound", {
          time: shortDuration(of.sound_s),
        })}
      {/if}
    </caption>
    <thead>
      <tr>
        <td></td>
        <th scope="col" title={t("peaks.count_title")}>{t("peaks.count")}</th>
        <th scope="col" title={t("peaks.percent_title")}>%</th>
        {#if last}<th scope="col" title={t("peaks.total_title")}>{t("peaks.total")}</th>{/if}
        <th scope="col" title={t("peaks.longest_title")}>{t("peaks.longest")}</th>
        <th scope="col" title={t("peaks.held_title")}>&gt; {HELD_S} s</th>
      </tr>
    </thead>
    <tbody>
      {#each rows(of) as { label, title, color, activity } (label)}
        <tr class:on={activity.count > 0} style:--c={color}>
          <th scope="row" {title}>{label}</th>
          <td
            class="count"
            title={"last_at" in activity && activity.last_at
              ? `${t("peaks.last_title")}: ${time(activity.last_at)}`
              : undefined}>{activity.count}</td
          >
          <td class="count">{activity.count ? formatPercent(activity) : "—"}</td>
          {#if last}<td>{activity.count ? shortDuration(activity.total_s) : "—"}</td>{/if}
          <td>{activity.count ? shortDuration(activity.longest_s) : "—"}</td>
          <td>{activity.count ? formatHeld(activity) : "—"}</td>
        </tr>
      {/each}
    </tbody>
  </table>
{/snippet}

{#if c}
  <div class="counters">
    <div class="periods">
      {@render period(
        t("peaks.window_of", { time: windowLabel(app.countersWindow) }),
        c.recent,
        false,
      )}
      {@render period(
        c.by === null
          ? t("peaks.since", { time: time(c.since) })
          : t("peaks.since_by", { time: time(c.since), name: c.by }),
        c,
        true,
      )}
    </div>
    {#if !bare}
    <div class="actions">
      {#if open}<button onclick={() => nav.open(path)}>{t("common.open_channel")}</button>{/if}
      <button
        disabled={!app.canSetCounters}
        title={t("peaks.reset_title")}
        onclick={() => app.resetCounters(links.members(path))}>↺ {t("common.reset")}</button
      >
    </div>
    {/if}
  </div>
{:else}
  <p class="muted">{t("loud.no_data")}</p>
{/if}

<style>
  .counters {
    font-variant-numeric: tabular-nums;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 8px;
  }
  .actions button {
    min-height: 38px;
    font-size: 0.85rem;
  }
  /* Side by side when there is room, else one under the other. */
  .periods {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(260px, 100%), 1fr));
    gap: 8px 20px;
    align-items: start;
  }
  table {
    width: 100%;
    table-layout: fixed;
    border-collapse: collapse;
    font-size: 0.8rem;
  }
  caption {
    padding-bottom: 2px;
    color: var(--muted);
    text-align: left;
  }
  th,
  td {
    padding: 3px 2px;
    border-top: 1px solid var(--line);
    font-weight: 400;
    text-align: right;
  }
  thead th,
  thead td {
    border-top: none;
    color: var(--muted);
    font-size: 0.72rem;
  }
  tr > :first-child {
    width: 40px;
    text-align: left;
  }
  tbody tr {
    color: var(--muted);
  }
  tbody .on {
    color: var(--text);
  }
  .on th,
  .on .count {
    color: var(--c);
    font-weight: 700;
  }
</style>
