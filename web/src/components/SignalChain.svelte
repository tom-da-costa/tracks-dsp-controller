<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // The path of the signal through one channel (top of its page): from the inputs routed to an
  // output to that output, or from an input to the outputs it feeds. A lit block changes the signal
  // and shows its main setting; a tap goes to its settings, and never changes anything.
  import { app } from "../lib/app.svelte";
  import { type BlockKey, channelChain, routedText } from "../lib/chain";
  import { links } from "../lib/links.svelte";
  import { slotLabel } from "../lib/nav.svelte";
  import type { InputChannel, OutputChannel } from "../lib/types";

  interface Props {
    channel: InputChannel | OutputChannel;
    path: string; // "inputs.0" / "outputs.3"
    onpick: (block: BlockKey) => void;
  }

  let { channel, path, onpick }: Props = $props();

  const isOutput = $derived(path.startsWith("outputs."));
  /** The inputs of an output, or the outputs of an input; of the whole group when merged. */
  const routed = $derived.by(() => {
    const members = links.members(path).map((p) => Number(p.split(".")[1]));
    const outputs = app.device?.outputs ?? [];
    const indexes = isOutput
      ? (app.device?.inputs ?? []).map((_, i) => i).filter((i) => members.some((o) => outputs[o]?.matrix[i]))
      : outputs.map((_, o) => o).filter((o) => members.some((i) => outputs[o]?.matrix[i]));
    const side = isOutput ? "inputs" : "outputs";
    return routedText(indexes, (i) => slotLabel(`${side}.${i}`).replace(/^(In|Out) /, ""));
  });
  const blocks = $derived(
    app.hello
      ? channelChain(channel, {
          profile: app.hello.profile,
          gateOff: app.hello.limits.gate_threshold_db[0],
          routed,
        })
      : [],
  );
</script>

{#snippet end()}
  <li class="end" style:--ch={app.color(path)}><span>{links.slot(path)}</span></li>
{/snippet}

<ol aria-label={t("chain.title")}>
  {#if !isOutput}{@render end()}{/if}
  {#each blocks as { key, label, on, text } (key)}
    <li>
      <button class:on class:mute={key === "mute"} onclick={() => onpick(key)}>
        <span>{t(label)}</span>
        {#if text}<small>{text}</small>{/if}
        {#if !on}<span class="sr">({t("change.off")})</span>{/if}
      </button>
    </li>
  {/each}
  {#if isOutput}{@render end()}{/if}
</ol>

<style>
  ol {
    list-style: none;
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 6px 0;
    margin: 0;
    padding: 0;
  }
  li {
    display: flex;
    align-items: center;
  }
  /* The wire from the block before; at the start of a row it shows that the path goes on. */
  li + li::before {
    content: "";
    width: 12px;
    height: 2px;
    background: var(--muted);
    opacity: 0.6;
  }
  button {
    position: relative;
    display: grid;
    align-content: center;
    justify-items: center;
    min-height: 40px;
    padding: 2px 9px;
    border-radius: 8px;
    background: none;
    color: var(--muted);
    font-size: 0.8rem;
    font-weight: 600;
    line-height: 1.2;
    white-space: nowrap;
  }
  small {
    font-size: 0.7rem;
    font-weight: 400;
    font-variant-numeric: tabular-nums;
  }
  .on {
    --lit: var(--accent);
    border-color: var(--lit);
    background: color-mix(in srgb, var(--lit) 16%, var(--panel));
    color: var(--text);
  }
  .on.mute {
    --lit: var(--danger);
  }
  .end span {
    padding: 0 6px;
    color: var(--ch);
    font-size: 0.8rem;
    font-weight: 700;
    white-space: nowrap;
  }
  .end:last-child span {
    padding-right: 0; /* at the edge of the page */
  }
  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  @media (max-width: 499px) {
    li + li::before {
      width: 8px;
    }
    button {
      padding: 2px 7px;
    }
  }
</style>
