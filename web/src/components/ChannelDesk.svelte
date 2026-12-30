<script lang="ts">
  import { t, tn, type TextKey } from "../lib/i18n/index.svelte";
  // Every setting of one channel, fitted to a large screen: the page does not scroll. At the left
  // its strip (meter, fader, mute, phase); at the top its name and signal path; then its response
  // graph, which takes the height left, and under it the settings: all of them when there is room
  // (`all`), else one tab at a time. `side`: the levels have a column of their own at the right.
  // On a smaller screen: ChannelDetail.
  import { app } from "../lib/app.svelte";
  import type { BlockKey } from "../lib/chain";
  import { deskPanes, type Pane, paneOf, shownPane } from "../lib/desk";
  import { setDeskLayout } from "../lib/layout";
  import { links } from "../lib/links.svelte";
  import { nav, slotLabel } from "../lib/nav.svelte";
  import type { InputChannel, OutputChannel } from "../lib/types";
  import ChannelCounters from "./ChannelCounters.svelte";
  import CrossoverSection from "./CrossoverSection.svelte";
  import DelaySection from "./DelaySection.svelte";
  import DynamicsSection from "./DynamicsSection.svelte";
  import EqChannel from "./EqChannel.svelte";
  import GeqSection from "./GeqSection.svelte";
  import LevelHistory from "./LevelHistory.svelte";
  import LiveStrip from "./LiveStrip.svelte";
  import NameEditor from "./NameEditor.svelte";
  import Popover from "./Popover.svelte";
  import RoutingRow from "./RoutingRow.svelte";
  import Section from "./Section.svelte";
  import SignalChain from "./SignalChain.svelte";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
    all: boolean;
    side: boolean;
  }

  let { path, all, side }: Props = $props();

  setDeskLayout();

  const isOutput = $derived(path.startsWith("outputs."));
  const index = $derived(Number(path.split(".")[1]));
  const input = $derived(isOutput ? undefined : (app.device?.inputs[index] as InputChannel | undefined));
  const output = $derived(isOutput ? (app.device?.outputs[index] as OutputChannel | undefined) : undefined);
  const channel = $derived(input ?? output);
  const meter = $derived(links.meter(path));
  /** The channels shown here: the whole link group with "Merge linked channels". */
  const members = $derived(links.members(path));
  const merged = $derived(members.length > 1);

  function channelAt(member: string) {
    const n = Number(member.split(".")[1]);
    return isOutput ? app.device?.outputs[n] : app.device?.inputs[n];
  }
  const linkedNames = $derived(
    (channel?.linked ?? []).map((i) => slotLabel(`${isOutput ? "outputs" : "inputs"}.${i}`)).join(", "),
  );

  const panes = $derived(deskPanes(isOutput, { all, side }));
  const pane = $derived(shownPane(nav.pane, panes));
  const names = $derived<Record<Pane, TextKey[]>>({
    set: ["channel.settings"],
    eq: ["param.eq"],
    misc: ["param.filters", "param.delay", ...(isOutput ? (["param.matrix"] as const) : [])],
    dyn: isOutput ? ["param.comp", "param.limit"] : ["param.gate"],
    geq: ["param.geq"],
    levels: ["channel.levels"],
  });

  let strip = $state<HTMLElement>();
  let settings = $state<HTMLElement>();
  let eq = $state<HTMLElement>();

  /** Shows the settings of a block of the signal path, and points at them. */
  function show(block: BlockKey) {
    if (app.screenLocked) return;
    if (block === "matrix" && !isOutput) {
      nav.selectParam("matrix"); // an input's routing is set on the outputs' side
      return;
    }
    const target = paneOf(block);
    if (target) nav.pane = target;
    const box = target === null ? strip : target === "eq" ? eq : settings;
    box?.animate([{ boxShadow: "0 0 0 3px var(--accent)" }, { boxShadow: "0 0 0 3px transparent" }], 900);
  }
</script>

{#snippet misc()}
  <div class="stack" class:apart={merged && pane === "misc"}>
    {#if channel}<DelaySection {channel} {path} rangeInTitle />{/if}
    {#if output}
      <Section id="routing" title={t("routing.title")} kind="matrix">
        <div class="routing">
          {#each members as member (member)}
            {@const memberOutput = app.device?.outputs[Number(member.split(".")[1])]}
            {#if memberOutput}
              {#if merged}<span class="muted">{slotLabel(member)}</span>{/if}
              <div class:whole={!merged}><RoutingRow channel={memberOutput} path={member} /></div>
            {/if}
          {/each}
        </div>
      </Section>
    {/if}
  </div>
{/snippet}

{#snippet dynamics()}
  {#if output}
    <DynamicsSection kind="compressor" {path} values={{ ...output.compressor }} {output} reduction={meter.comp} upright />
    <DynamicsSection kind="limiter" {path} values={{ ...output.limiter }} {output} reduction={meter.limit} upright />
  {:else if input}
    <DynamicsSection kind="gate" {path} values={{ ...input.gate }} upright />
  {/if}
{/snippet}

{#snippet levels()}
  <LevelHistory {path} />
  <Section id="peaks" title={t("peaks.title")}><ChannelCounters {path} /></Section>
{/snippet}

{#if !channel}
  <p class="muted">{t("channel.none")}</p>
{:else}
  <div class="desk" class:side style:--ch={app.color(path)}>
    <div class="strip" bind:this={strip}>
      <!-- Another channel: not the peak and the CLIP held for the previous one. -->
      {#key path}<LiveStrip {path} page />{/key}
    </div>

    <div class="head">
      <div class="name" class:long={merged}>
        <Popover title={t("channel.rename")}>
          {#snippet button()}
            <strong>{links.slot(path)}{links.mark(path)}</strong>
            <span class="text">{links.name(path)}</span>
            <span aria-hidden="true">✎</span>
          {/snippet}
          <div class="names">
            {#each members as member, i (member)}
              {@const memberChannel = channelAt(member)}
              {#if memberChannel}
                <NameEditor
                  channel={memberChannel}
                  path={member}
                  label={merged ? slotLabel(member) : undefined}
                  hint={i === members.length - 1}
                />
              {/if}
            {/each}
            {#if merged}
              <p class="linked">{t("channel.merged")}</p>
            {:else if channel.linked.length}
              <p class="linked">{tn("channel.linked", channel.linked.length, { names: linkedNames })}</p>
            {/if}
          </div>
        </Popover>
      </div>
      <SignalChain {channel} {path} onpick={show} />
    </div>

    <div class="eq" bind:this={eq}><EqChannel {path} id="peq" bands={all || pane === "eq"} /></div>

    {#if panes.length > 1}
      <div class="tabs" role="tablist" aria-label={t("channel.settings")}>
        {#each panes as key (key)}
          <button
            role="tab"
            class:on={pane === key}
            aria-selected={pane === key}
            disabled={app.screenLocked && pane !== key}
            onclick={() => (nav.pane = key)}>{names[key].map((k) => t(k)).join(" · ")}</button
          >
        {/each}
      </div>
    {/if}

    {#if pane !== "eq"}
      <div class={["settings", pane, isOutput && "output", isOutput && merged && "merged"]} bind:this={settings}>
        {#if pane === "set"}
          <CrossoverSection {channel} {path} />
          {@render dynamics()}
          {@render misc()}
        {:else if pane === "misc"}
          <CrossoverSection {channel} {path} />
          {@render misc()}
        {:else if pane === "dyn"}
          {@render dynamics()}
        {:else if pane === "geq" && input}
          <GeqSection channel={input} {path} />
        {:else if pane === "levels"}
          {@render levels()}
        {/if}
      </div>
    {/if}

    {#if side}<div class="levels-side">{@render levels()}</div>{/if}
  </div>
{/if}

<style>
  .desk {
    flex: 1;
    /* Less room only while a tablet's keyboard is open: the page scrolls then. */
    min-height: 580px;
    display: grid;
    grid-template-columns: 148px minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr) auto auto;
    gap: 8px;
  }
  .desk.side {
    grid-template-columns: 148px minmax(0, 1fr) 420px;
  }
  .desk > * {
    grid-column: 2;
    min-height: 0;
    border-radius: var(--radius); /* of the outline drawn by show() */
  }
  .strip {
    grid-area: 1 / 1 / -1 / 2;
    --strip-w: 100%;
    display: flex;
  }
  .levels-side {
    grid-area: 1 / 3 / -1 / 4;
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    gap: 8px;
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
  }
  /* Tight: the name is cut first, then the signal path goes on a second row. */
  .name {
    flex: 0 1000 auto;
    min-width: 120px;
  }
  .name.long {
    min-width: 200px; /* "Out 1+2+3+4" */
  }
  .head > :global(ol) {
    flex: 0 1 auto;
  }
  @media (max-width: 1279px) {
    .head :global(li + li::before) {
      width: 6px;
    }
    .head :global(li button) {
      padding-inline: 6px;
    }
  }
  .name :global(.opener) {
    max-width: 100%;
    min-height: 40px;
    padding: 0 12px;
    border: 2px solid var(--ch);
    background: none;
    color: var(--ch);
    font-size: 1.05rem;
    display: flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .name .text {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .names {
    display: grid;
    gap: 6px;
    width: 340px;
  }
  .linked {
    margin: 4px 0 0;
    padding: 8px 10px;
    border-radius: 6px;
    background: var(--panel-2);
    font-size: 0.85rem;
  }
  .tabs {
    display: flex;
    gap: 6px;
  }
  .tabs button {
    flex: 1;
    min-height: 38px;
    padding: 0 8px;
    font-size: 0.9rem;
    font-weight: 600;
    white-space: nowrap;
  }
  .tabs .on {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 14%, var(--panel));
    color: var(--accent);
  }
  /* The same height for every tab: the graph does not move from one to the other. */
  .settings {
    height: 326px;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-auto-rows: minmax(0, 1fr);
    gap: 8px;
  }
  .set {
    grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.2fr) minmax(0, 1fr);
  }
  .set.output {
    grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.25fr) minmax(0, 1fr) minmax(0, 1fr);
  }
  .misc {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .dyn.output {
    grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  }
  .levels {
    grid-template-columns: minmax(0, 1fr) minmax(574px, 2fr); /* the two tables side by side */
  }
  .stack {
    min-height: 0;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 8px;
  }
  /* A merged group has one row of routing per output: room for two of them under the delay when
     everything is shown, else a column of their own. The card scrolls when there are more. */
  .set.merged {
    height: 372px;
  }
  .misc.merged {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.85fr);
  }
  .stack.apart {
    grid-template-columns: minmax(326px, 1fr) minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
  }
  .routing {
    height: 100%;
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-content: start;
    align-items: center;
    gap: 4px 8px;
    overflow: hidden auto;
  }
  .whole {
    grid-column: 1 / -1;
  }
</style>
