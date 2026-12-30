<script lang="ts">
  import { t, tn } from "../lib/i18n/index.svelte";
  // Every setting of one channel at once, on a computer or a large tablet: no scrolling, no tabs
  // (ChannelsView reduces the page to fit the screen). At the left its strip (meter, fader, mute,
  // phase); at the top its name and signal path; then its response graph and EQ, beside its level
  // history and counters; at the bottom its other settings. On a smaller screen: ChannelDetail.
  import { app } from "../lib/app.svelte";
  import type { BlockKey } from "../lib/chain";
  import { setDeskLayout } from "../lib/layout";
  import { links } from "../lib/links.svelte";
  import { nav, slotLabel } from "../lib/nav.svelte";
  import type { InputChannel, OutputChannel } from "../lib/types";
  import ChannelCounters from "./ChannelCounters.svelte";
  import CrossoverSection from "./CrossoverSection.svelte";
  import DelaySection from "./DelaySection.svelte";
  import DynamicsGraph from "./DynamicsGraph.svelte";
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
  }

  let { path }: Props = $props();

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

  let strip = $state<HTMLElement>();
  let eq = $state<HTMLElement>();

  /** The card of each block of the signal path; gain, mute and phase are in the strip. */
  const CARDS: Partial<Record<BlockKey, string>> = {
    matrix: "routing",
    filters: "crossover",
    geq: "geq",
    gate: "gate",
    delay: "delay",
    comp: "compressor",
    limit: "limiter",
  };

  /** Points at the settings of a block of the signal path. */
  function show(block: BlockKey) {
    if (block === "matrix" && !isOutput) {
      nav.selectParam("matrix"); // an input's routing is set on the outputs' side
      return;
    }
    const id = CARDS[block];
    const card = id ? document.getElementById(`section-${id}`) : block === "eq" ? eq : strip;
    card?.animate([{ boxShadow: "0 0 0 3px var(--accent)" }, { boxShadow: "0 0 0 3px transparent" }], 900);
  }
</script>

{#if !channel}
  <p class="muted">{t("channel.none")}</p>
{:else}
  <div class="desk" style:--ch={app.color(path)}>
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

    <div class="main">
      <div class="column">
        <div class="eq" bind:this={eq}><EqChannel {path} id="peq" /></div>
        {#if input}
          <div class="settings">
            <CrossoverSection {channel} {path} />
            <DelaySection {channel} {path} rangeInTitle />
          </div>
        {/if}
      </div>
      <div class="levels">
        <LevelHistory {path} />
        <Section id="peaks" title={t("peaks.title")}>
          {#snippet actions()}
            <button
              class="reset"
              disabled={!app.canSetCounters}
              title={t("peaks.reset_title")}
              onclick={() => app.resetCounters(members)}>↺ {t("common.reset")}</button
            >
          {/snippet}
          <ChannelCounters {path} bare />
        </Section>
        {#if input}
          <div class="gate">
            <DynamicsSection kind="gate" {path} values={{ ...input.gate }} upright />
          </div>
        {/if}
      </div>
    </div>

    {#if output}
      <div class="settings output" class:merged>
        <CrossoverSection {channel} {path} />
        <!-- One graph for the two: twice as wide as one each. -->
        <div class="card dynamics">
          <DynamicsSection kind="compressor" {path} values={{ ...output.compressor }} reduction={meter.comp} upright curve={false} />
          <div class="curves">
            <p class="muted">{t("dyn.curve")}</p>
            <DynamicsGraph kind="both" compressor={output.compressor} limiter={output.limiter} signal={meter} fill />
          </div>
          <DynamicsSection kind="limiter" {path} values={{ ...output.limiter }} reduction={meter.limit} upright curve={false} />
        </div>
        <div class="stack">
          <DelaySection {channel} {path} rangeInTitle />
          <Section id="routing" title={t("routing.title")} kind="matrix">
            <div class="routing" class:many={members.length > 2}>
              {#each members as member (member)}
                {@const memberOutput = app.device?.outputs[Number(member.split(".")[1])]}
                {#if memberOutput}
                  {#if merged}<span class="muted">{slotLabel(member)}</span>{/if}
                  <div class:whole={!merged}><RoutingRow channel={memberOutput} path={member} /></div>
                {/if}
              {/each}
            </div>
          </Section>
        </div>
      </div>
    {:else if input}
      <GeqSection channel={input} {path} />
    {/if}
  </div>
{/if}

<style>
  .desk {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 148px minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr) auto auto;
    gap: 8px;
  }
  .desk > :global(*) {
    grid-column: 2;
    min-width: 0;
    min-height: 0;
  }
  .desk > .strip {
    grid-area: 1 / 1 / -1 / 2;
    --strip-w: 100%;
    display: flex;
  }
  .strip,
  .eq {
    border-radius: var(--radius); /* of the outline drawn by show() */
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
  .main {
    display: grid;
    grid-template-columns: minmax(0, 1fr) clamp(420px, 26%, 480px);
    grid-template-rows: minmax(0, 1fr);
    gap: 8px;
  }
  .column,
  .levels {
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .eq,
  .levels > :global(:first-child) {
    flex: 1; /* the graphs take the height left */
    min-height: 0;
  }
  .gate {
    height: 268px;
    display: grid;
    grid-template-rows: minmax(0, 1fr);
  }
  .reset {
    min-height: 32px;
    padding: 0 10px;
    font-size: 0.8rem;
  }
  .settings {
    display: grid;
    grid-template-columns: minmax(0, 1.6fr) minmax(326px, 1fr);
    gap: 8px;
  }
  .settings.output {
    height: 340px;
    grid-template-columns: minmax(264px, 1fr) minmax(0, 3fr) minmax(326px, 1.1fr);
    grid-template-rows: minmax(0, 1fr);
  }
  .settings.merged {
    height: 386px; /* a row of routing per output of the group */
  }
  .dynamics {
    padding: 0 12px;
    min-height: 0;
    display: grid;
    grid-template-columns: 268px minmax(0, 1fr) 208px;
    gap: 14px;
  }
  .dynamics > :global(section.card) {
    padding: 4px 0;
    border: none;
    background: none;
  }
  .curves {
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 4px 0 8px;
  }
  .curves p {
    display: grid;
    align-content: center;
    min-height: 42px;
    margin: 0;
    font-size: 0.75rem;
    line-height: 1.2;
    text-align: center;
  }
  .stack {
    min-height: 0;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 8px;
  }
  /* One row per output of a merged group. The card scrolls beyond four. */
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
  .many :global(button) {
    min-height: 24px;
    padding: 0;
  }
  .many :global(small) {
    display: none;
  }
</style>
