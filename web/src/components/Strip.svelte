<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  import { app } from "../lib/app.svelte";
  import { links } from "../lib/links.svelte";
  import { nav } from "../lib/nav.svelte";
  import type { Channel } from "../lib/types";
  import Fader from "./Fader.svelte";
  import Meter from "./Meter.svelte";

  interface Props {
    channel: Channel;
    path: string; // "inputs.0" / "outputs.3"
  }

  let { channel, path }: Props = $props();

  // Merged over the link group when "Merge linked channels" is on.
  const meter = $derived(links.meter(path));
  const level = $derived(meter.level);
  const clip = $derived(meter.clip);
  const limit = $derived(meter.limit);
  const comp = $derived(meter.comp);
  const floor = $derived(app.hello?.profile.meter_floor_db ?? -90);
</script>

<section class="strip" class:muted={channel.mute} style:--ch={app.color(path)}>
  <button
    class="name"
    title={t("strip.open_title", { slot: links.slot(path), name: links.name(path) })}
    onclick={() => nav.open(path)}
  >
    <span class="slot"
      >{links.slot(path)}{#if links.mark(path)}<span
          class="link"
          title={t("strip.linked_title")}>🔗</span
        >{/if}</span
    >
    <span class="label">{links.name(path)}</span>
  </button>
  <div class="body">
    <Meter {level} {clip} {limit} {comp} {floor} />
    <Fader
      value={channel.gain_db}
      label={links.name(path)}
      disabled={app.readOnly}
      onchange={(db) => app.set(`${path}.gain_db`, db)}
    />
  </div>
  <div class="buttons">
    <button
      class="mute"
      class:on={channel.mute}
      disabled={app.readOnly}
      aria-pressed={channel.mute}
      onclick={() => app.set(`${path}.mute`, !channel.mute)}>MUTE</button
    >
    <button
      class="phase"
      class:on={channel.phase}
      disabled={app.readOnly}
      aria-pressed={channel.phase}
      title={t("strip.phase_title")}
      onclick={() => app.set(`${path}.phase`, !channel.phase)}>Ø</button
    >
  </div>
</section>

<style>
  .strip {
    /* --strip-w: the width set on a phone (Mixer); unset, 80 to 120 px. */
    flex: 1 0 var(--strip-w, 80px);
    max-width: var(--strip-w, 120px);
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    /* 4 px at the usual width, down to 2 px for a narrow strip */
    padding: 8px clamp(2px, calc((var(--strip-w, 80px) - 60px) / 4), 4px);
    container-type: inline-size; /* Fader narrows its knob in a very narrow strip */
    background: var(--panel);
    /* The channel's colour, dimmed, as in ParamStrips. */
    border: 1px solid color-mix(in srgb, var(--ch) 50%, var(--line));
    border-radius: var(--radius);
  }
  .name {
    border: 2px solid var(--ch);
    color: var(--ch);
    display: grid;
    min-height: 40px;
    padding: 2px 4px;
    line-height: 1.15;
    text-align: center;
    min-width: 0;
  }
  .name span {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .slot {
    font-size: 0.7rem;
    color: inherit;
  }
  .link {
    margin-left: 2px;
    font-size: 0.6rem;
  }
  .label {
    font-weight: 600;
    font-size: 0.85rem;
  }
  .body {
    /* No shrinking below the fader's own height: it would overflow under MUTE and hide −. */
    flex: 1;
    display: flex;
    gap: 4px;
    justify-content: center;
  }
  .buttons {
    display: grid;
    gap: 6px;
  }
  .buttons button {
    padding: 0;
    font-weight: 700;
    font-size: 0.8rem;
  }
  .mute.on {
    background: var(--danger);
    border-color: var(--danger);
    color: #fff;
  }
  .phase.on {
    background: var(--info);
    border-color: var(--info);
    color: #000;
  }
  .strip.muted {
    /* Muted: red diagonal hatching (the name keeps its channel colour, which can itself be
       red). */
    background-image: repeating-linear-gradient(
      -45deg,
      rgb(255 77 94 / 0.3) 0 4px, /* --danger at 30 % */
      transparent 4px 16px
    );
  }
  /* Short screen (a phone in landscape): tighter, so that MUTE and Ø stay on screen. */
  @media (max-height: 499px) {
    .strip {
      gap: 4px;
      padding-block: 4px;
    }
    .name {
      flex: none; /* the fader shrinks first: the name stays readable */
      min-height: 0;
      padding: 1px 4px;
    }
    .buttons {
      gap: 4px;
    }
    .buttons button {
      min-height: 32px;
    }
  }
</style>
