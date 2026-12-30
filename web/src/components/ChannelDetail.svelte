<script lang="ts">
  import { t, tn } from "../lib/i18n/index.svelte";
  // Every setting of one channel (the "Channels" tab), as a scrolling page. On a large screen:
  // ChannelDesk.
  import { tick } from "svelte";
  import { app } from "../lib/app.svelte";
  import type { BlockKey } from "../lib/chain";
  import { links } from "../lib/links.svelte";
  import { nav, slotLabel } from "../lib/nav.svelte";
  import type { InputChannel, OutputChannel } from "../lib/types";
  import ChannelCounters from "./ChannelCounters.svelte";
  import ChannelMain from "./ChannelMain.svelte";
  import CrossoverSection from "./CrossoverSection.svelte";
  import DelaySection from "./DelaySection.svelte";
  import DynamicsSection from "./DynamicsSection.svelte";
  import EqChannel from "./EqChannel.svelte";
  import GeqSection from "./GeqSection.svelte";
  import LevelBar from "./LevelBar.svelte";
  import LevelHistory from "./LevelHistory.svelte";
  import NameEditor from "./NameEditor.svelte";
  import RoutingSection from "./RoutingSection.svelte";
  import Section from "./Section.svelte";
  import SignalChain from "./SignalChain.svelte";

  interface Props {
    path: string; // "inputs.0" / "outputs.3"
  }

  let { path }: Props = $props();

  const isOutput = $derived(path.startsWith("outputs."));
  const index = $derived(Number(path.split(".")[1]));
  const device = $derived(app.device);
  const input = $derived(isOutput ? undefined : (device?.inputs[index] as InputChannel | undefined));
  const output = $derived(isOutput ? (device?.outputs[index] as OutputChannel | undefined) : undefined);
  const channel = $derived(input ?? output);
  const limit = $derived(isOutput ? (app.meters?.limit?.[index] ?? null) : null);
  const comp = $derived(isOutput ? (app.meters?.comp?.[index] ?? null) : null);
  /** The channels shown here: the whole link group with "Merge linked channels". */
  const members = $derived(links.members(path));
  const merged = $derived(members.length > 1);
  function outputAt(member: string): OutputChannel | undefined {
    return device?.outputs[Number(member.split(".")[1])];
  }
  function channelAt(member: string) {
    const n = Number(member.split(".")[1]);
    return isOutput ? device?.outputs[n] : device?.inputs[n];
  }
  const linkedNames = $derived(
    (channel?.linked ?? [])
      .map((i) => slotLabel(`${isOutput ? "outputs" : "inputs"}.${i}`))
      .join(", "),
  );

  /** The section of each block of the signal path. */
  const SECTIONS: Record<BlockKey, string> = {
    matrix: "routing",
    gain: "channel",
    mute: "channel",
    phase: "channel",
    filters: "crossover",
    eq: "peq",
    geq: "geq",
    gate: "gate",
    delay: "delay",
    comp: "compressor",
    limit: "limiter",
  };

  /** Unfolds the settings of a block of the signal path and scrolls to them. */
  async function show(block: BlockKey) {
    if (block === "matrix" && !isOutput) {
      nav.selectParam("matrix"); // an input's routing is set on the outputs' side
      return;
    }
    const id = block === "matrix" && merged ? `routing@${members[0]}` : SECTIONS[block];
    nav.sections[id] = true;
    await tick();
    const section = document.getElementById(`section-${id}`);
    // The EQ from its graph, above its bands.
    (block === "eq" ? section?.parentElement : section)?.scrollIntoView({ block: "start" });
  }
</script>

{#if !channel}
  <p class="muted">{t("channel.none")}</p>
{:else}
  <div class="detail">
    <div class="top">
      <div class="head">
        <h2 style:--ch={app.color(path)}>
          {links.slot(path)} <span class="name">{links.name(path)}</span>
        </h2>
        <SignalChain {channel} {path} onpick={show} />
      </div>
      <!-- Another channel: not the peak and the CLIP held for the previous one. -->
      {#key path}<LevelBar {path} indicators />{/key}
    </div>

    {#if merged}
      <p class="linked">{t("channel.merged")}</p>
    {:else if channel.linked.length}
      <p class="linked">{tn("channel.linked", channel.linked.length, { names: linkedNames })}</p>
    {/if}

    <LevelHistory {path} />
    <Section id="channel" title={t("channel.channel")}>
      <ChannelMain {channel} {path}>
        {#snippet names()}
          {#if merged}
            <div class="names">
              {#each members as member, i (member)}
                {@const memberChannel = channelAt(member)}
                {#if memberChannel}
                  <NameEditor
                    channel={memberChannel}
                    path={member}
                    label={slotLabel(member)}
                    hint={i === members.length - 1}
                  />
                {/if}
              {/each}
            </div>
          {:else}
            <NameEditor {channel} {path} />
          {/if}
        {/snippet}
      </ChannelMain>
    </Section>
    <div class="eq"><EqChannel {path} id="peq" /></div>

    <div class="sections">
      <DelaySection {channel} {path} rangeInTitle />
      {#if output}
        {#each members as member (member)}
          {@const memberOutput = outputAt(member)}
          {#if memberOutput}
            <RoutingSection
              channel={memberOutput}
              path={member}
              id={merged ? `routing@${member}` : "routing"}
              title={merged ? t("routing.title_slot", { slot: slotLabel(member) }) : t("routing.title")}
            />
          {/if}
        {/each}
      {/if}
      <CrossoverSection {channel} {path} />
      {#if input}
        <DynamicsSection kind="gate" {path} values={{ ...input.gate }} />
        <GeqSection channel={input} {path} startOpen={false} />
      {/if}
    </div>
    {#if output}
      <div class="dynamics">
        <div class="pair">
          <DynamicsSection kind="compressor" {path} values={{ ...output.compressor }} {output} reduction={comp} upright />
          <DynamicsSection kind="limiter" {path} values={{ ...output.limiter }} {output} reduction={limit} upright />
        </div>
      </div>
    {/if}
    <Section id="peaks" title={t("peaks.title")}><ChannelCounters {path} /></Section>
  </div>
{/if}

<style>
  .detail {
    max-width: 1200px;
    margin: 0 auto;
  }
  .top {
    display: grid;
    gap: 8px;
    margin-bottom: 10px;
  }
  /* The name, and the signal path at the right end, under it when there is no room. */
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 16px;
  }
  .head > :global(ol) {
    margin-left: auto;
  }
  h2 {
    margin: 0;
    max-width: 100%;
    padding: 2px 12px;
    border: 2px solid var(--ch);
    border-radius: var(--radius);
    color: var(--ch);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  h2 .name {
    font-weight: 400;
  }
  .linked {
    margin: -4px 0 10px;
    padding: 8px 10px;
    border-radius: 6px;
    background: var(--panel-2);
    font-size: 0.85rem;
  }
  .eq {
    margin-bottom: 10px;
  }
  .sections {
    columns: 2 420px;
    column-gap: 10px;
  }
  /* Compressor and limiter side by side, on the same width as the two columns above. */
  .dynamics {
    container-type: inline-size;
  }
  @container (min-width: 850px) {
    .pair {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 10px;
      align-items: start;
      margin-top: 10px; /* the margin of the cards above ends with their column */
    }
  }
  .names {
    display: grid;
    gap: 6px;
  }
</style>
