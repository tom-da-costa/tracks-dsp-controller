<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Channels" tab: one sub-tab per channel (per link group with "Merge linked channels"), each
  // showing all of its settings: fitted to the screen when it is large enough (ChannelDesk), else a
  // scrolling page (ChannelDetail).
  import { untrack } from "svelte";
  import { app } from "../lib/app.svelte";
  import { deskLayout, type DeskLayout } from "../lib/desk";
  import { links } from "../lib/links.svelte";
  import { nav } from "../lib/nav.svelte";
  import ChannelDesk from "./ChannelDesk.svelte";
  import ChannelDetail from "./ChannelDetail.svelte";
  import ChipBar from "./ChipBar.svelte";

  const device = $derived(app.device);
  const items = $derived([
    ...(device?.inputs ?? []).map((c, i) => ({ path: `inputs.${i}`, name: c.name })),
    ...(device?.outputs ?? []).map((c, i) => ({ path: `outputs.${i}`, name: c.name })),
  ]
    .filter(({ path }) => links.isShown(path))
    .map(({ path }) => ({
      key: path,
      label: links.slot(path),
      sub: links.name(path),
      color: app.color(path),
    })));
  // A merged member (from a link or the URL) opens its group's lead.
  const current = $derived(links.lead(nav.channel));

  let width = $state(0);
  let height = $state(0);
  /** Undefined until measured; null: the scrolling page. */
  let layout = $state.raw<DeskLayout | null>();

  // The keyboard of a tablet can take half of the page: the layout stays as it is while a text
  // field has the focus, and a little longer, until the keyboard is gone, or that field would be
  // removed. Checked again and again: a field removed with the focus sends no event.
  const KEYBOARD_MS = 600;
  let typing = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  function fit() {
    clearTimeout(timer);
    const focused = document.activeElement instanceof HTMLInputElement;
    if (focused || typing) timer = setTimeout(fit, KEYBOARD_MS);
    else layout = deskLayout(width, height);
    typing = focused;
  }
  $effect(() => {
    void height;
    if (width) untrack(fit);
  });
  $effect(() => () => clearTimeout(timer));
</script>

<div
  class="page"
  class:fitted={layout}
  bind:clientWidth={width}
  bind:clientHeight={height}
>
  <ChipBar
    {items}
    selected={current}
    onselect={(p) => nav.selectChannel(p)}
    label={t("channel.channel")}
    centered
  />
  {#if layout}
    <ChannelDesk path={current} all={layout.all} side={layout.side} />
  {:else if layout === null}
    <ChannelDetail path={current} />
  {/if}
</div>

<style>
  /* The room there is, whatever the height of the content: this is what picks the layout. */
  .page {
    height: 100%;
  }
  .page:not(.fitted) > :global(.detail) {
    padding-bottom: 12px; /* the page's own is above the part that overflows */
  }
  .fitted {
    display: flex;
    flex-direction: column;
  }
</style>
