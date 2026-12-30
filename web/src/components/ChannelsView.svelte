<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "Channels" tab: one sub-tab per channel (per link group with "Merge linked channels"), each
  // showing all of its settings: at once, reduced to fit the screen (ChannelDesk), or on a small
  // screen as a scrolling page (ChannelDetail).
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

<div class="page" class:fitted={layout} bind:clientWidth={width} bind:clientHeight={height}>
  <div
    class="content"
    style:width={layout && `${layout.width}px`}
    style:height={layout && `${layout.height}px`}
    style:transform={layout && layout.scale < 1 ? `scale(${layout.scale})` : undefined}
  >
    <ChipBar
      {items}
      selected={current}
      onselect={(p) => nav.selectChannel(p)}
      label={t("channel.channel")}
      centered
    />
    {#if layout}
      <ChannelDesk path={current} />
    {:else if layout === null}
      <ChannelDetail path={current} />
    {/if}
  </div>
</div>

<style>
  /* The room there is, whatever the height of the content: this is what picks the layout. */
  .page {
    position: relative;
    height: 100%;
  }
  .page:not(.fitted) > .content {
    padding-bottom: 12px; /* the page's own is above the part that overflows */
  }
  /* Reduced with a transform rather than a CSS zoom: every browser then measures it in screen px
     (lib/zoom.ts). */
  .fitted > .content {
    position: absolute;
    top: 0;
    left: 0;
    transform-origin: 0 0;
    display: flex;
    flex-direction: column;
  }
</style>
