<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Gain, mute (unless `mute` is false) and phase of one channel. With `names` (its name
  // editor(s), on the channel page) the block is laid out for a full-width card: the names
  // beside the gain, mute and phase below over the whole width; stacked when it is narrow.
  import type { Snippet } from "svelte";
  import { app } from "../lib/app.svelte";
  import { formatDb, gainStep } from "../lib/scale";
  import type { Channel } from "../lib/types";
  import Field from "./Field.svelte";

  interface Props {
    channel: Channel;
    path: string;
    mute?: boolean;
    names?: Snippet;
  }

  let { channel, path, mute = true, names }: Props = $props();

  const limits = $derived(app.hello?.limits);
</script>

{#snippet gain()}
  {#if limits}
    <Field
      label={t("param.gain")}
      value={channel.gain_db}
      min={limits.gain_db[0]}
      max={limits.gain_db[1]}
      unit="dB"
      next={gainStep}
      resolution={0.1}
      origin={0}
      format={(v) => formatDb(v)}
      disabled={!app.editable("gain_db")}
      onchange={(v) => app.set(`${path}.gain_db`, v)}
    />
  {/if}
{/snippet}

{#if names}
  <div class="wide">
    <div class="columns">
      <div class="names">{@render names()}</div>
      <div>{@render gain()}</div>
    </div>
  </div>
{:else}
  {@render gain()}
{/if}
<div class="toggles" class:single={!mute}>
  {#if mute}
    <button
      class="switch danger"
      class:on={channel.mute}
      disabled={!app.editable("mute")}
      aria-pressed={channel.mute}
      onclick={() => app.set(`${path}.mute`, !channel.mute)}>{t("common.mute")}</button
    >
  {/if}
  <button
    class="switch"
    class:on={channel.phase}
    disabled={!app.editable("phase")}
    aria-pressed={channel.phase}
    title={t("strip.phase_title")}
    onclick={() => app.set(`${path}.phase`, !channel.phase)}>{t("channel.phase")}</button
  >
</div>

<style>
  .wide {
    container-type: inline-size;
  }
  .columns {
    display: grid;
    gap: 8px 24px;
  }
  @container (min-width: 600px) {
    /* The name takes the room of its 8 characters, the gain slider all the rest. */
    .columns {
      --name-w: calc(10ch + 26px);
      --label-w: max-content;
      grid-template-columns: max-content minmax(0, 1fr);
    }
    .names :global(.hint) {
      width: 0; /* wraps under the field instead of widening the column */
      min-width: 100%;
    }
  }
  .toggles {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin: 8px 0;
  }
  .toggles.single {
    grid-template-columns: 1fr;
  }
</style>
