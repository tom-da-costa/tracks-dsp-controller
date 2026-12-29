<script lang="ts">
  import { i18n, t } from "../lib/i18n/index.svelte";
  // What one channel did (issue #68): its highest level, then how many times and how long CLIP,
  // CMP and LIM were on, over the sliding period and since the last reset. On the channel page and,
  // with `named`, as a card of the Peaks tab.
  import { app } from "../lib/app.svelte";
  import { formatDuration, formatTime, windowLabel } from "../lib/counters";
  import { links } from "../lib/links.svelte";
  import { nav } from "../lib/nav.svelte";
  import { COMP_COLOR, formatDb, LIMIT_COLOR } from "../lib/scale";
  import type { Activity, ActivitySinceReset } from "../lib/types";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
    /** With the channel's name, which opens its page. */
    named?: boolean;
  }

  let { path, named = false }: Props = $props();

  const c = $derived(links.counters(path));
  const time = (at: number) => formatTime(at, i18n.html);

  interface Row {
    label: string;
    title: string;
    color: string;
    activity: Activity | ActivitySinceReset;
  }

  function rows(of: { clip: Activity; comp: Activity | null; limit: Activity | null }): Row[] {
    const all = [
      { label: "CLIP", title: t("meter.clip"), color: "var(--danger)", activity: of.clip },
      { label: "CMP", title: t("meter.compressor"), color: COMP_COLOR, activity: of.comp },
      { label: "LIM", title: t("meter.limiter"), color: LIMIT_COLOR, activity: of.limit },
    ];
    return all.flatMap(({ activity, ...row }) => (activity ? [{ ...row, activity }] : []));
  }
</script>

{#snippet period(caption: string, list: Row[], last: boolean)}
  <table>
    <caption>{caption}</caption>
    <thead>
      <tr>
        <td></td>
        <th scope="col" title={t("peaks.count_title")}>{t("peaks.count")}</th>
        <th scope="col" title={t("peaks.total_title")}>{t("peaks.total")}</th>
        <th scope="col" title={t("peaks.longest_title")}>{t("peaks.longest")}</th>
        {#if last}<th scope="col" title={t("peaks.last_title")}>{t("peaks.last")}</th>{/if}
      </tr>
    </thead>
    <tbody>
      {#each list as { label, title, color, activity } (label)}
        <tr class:on={activity.count > 0} style:--c={color}>
          <th scope="row" {title}>{label}</th>
          <td class="count">{activity.count}</td>
          <td>{activity.count ? formatDuration(activity.total_s) : "—"}</td>
          <td>{activity.count ? formatDuration(activity.longest_s) : "—"}</td>
          {#if last}
            <td>{"last_at" in activity && activity.last_at ? time(activity.last_at) : "—"}</td>
          {/if}
        </tr>
      {/each}
    </tbody>
  </table>
{/snippet}

{#if c}
  <div class="counters">
    <div class="head">
      {#if named}
        <button
          class="name"
          style:--ch={app.color(path)}
          onclick={() => nav.open(path)}
          title={t("common.open_channel")}
        >
          <span class="slot">{links.slot(path)}{links.mark(path)}</span>
          <strong>{links.name(path)}</strong>
        </button>
      {/if}
      <span class="max"
        >max {formatDb(c.peak_db)} dBu
        {#if c.peak_at !== null}<small>{time(c.peak_at)}</small>{/if}</span
      >
      <button
        class="reset"
        disabled={!app.canSetCounters}
        aria-label={`${t("common.reset")} ${links.slot(path)}`}
        title={t("peaks.reset_title")}
        onclick={() => app.resetCounters(links.members(path))}>↺</button
      >
    </div>
    <div class="periods">
      {@render period(
        t("peaks.window_of", { time: windowLabel(app.settings?.counters_window_s ?? 600) }),
        rows(c.recent),
        false,
      )}
      {@render period(
        c.by === null
          ? t("peaks.since", { time: time(c.since) })
          : t("peaks.since_by", { time: time(c.since), name: c.by }),
        rows(c),
        true,
      )}
    </div>
  </div>
{:else}
  <p class="muted">{t("loud.no_data")}</p>
{/if}

<style>
  .counters {
    font-variant-numeric: tabular-nums;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 6px;
  }
  .name {
    display: grid;
    flex: 0 1 auto;
    min-width: 0;
    min-height: 40px;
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
  .max {
    display: grid;
    line-height: 1.2;
    white-space: nowrap;
  }
  .name ~ .reset {
    margin-left: 0;
  }
  .name + .max {
    margin-left: auto;
    text-align: right;
  }
  small {
    color: var(--muted);
    font-size: 0.75rem;
  }
  .reset {
    flex: none;
    margin-left: auto;
    width: 40px;
    min-height: 40px;
    padding: 0;
    font-size: 1.1rem;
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
  tr > :nth-child(2) {
    width: 46px;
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
