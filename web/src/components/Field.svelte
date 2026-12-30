<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // One numeric parameter: label, value (tap to type), − / + steppers and a knob-drag slider.
  // A row with a horizontal slider, or a column with a vertical one (lib/layout.ts).
  import type { Snippet } from "svelte";
  import { uprightFields } from "../lib/layout";
  import { holdRepeat } from "../lib/repeat";
  import { throttleLatest } from "../lib/throttle";
  import { type Direction, parseNumber, type Scale, snap } from "../lib/scale";
  import Slider from "./Slider.svelte";

  interface Props {
    label: string;
    value: number;
    min: number;
    max: number;
    unit?: string;
    /** Stepper increment: the device's resolution, unless `next` is given. */
    step?: number;
    /** One device step from `value` (values the device does not store on a uniform grid). */
    next?: (value: number, direction: Direction) => number;
    /** Values are rounded to a multiple of this; omit to only clamp (the server quantises). */
    resolution?: number;
    scale?: Scale;
    digits?: number;
    origin?: number;
    format?: (value: number) => string;
    slider?: boolean;
    /** End of the slider when it covers less than the whole range (− / + and a typed value
     * still reach `max`). Beyond it, the slider is disabled. */
    sliderMax?: number;
    disabled?: boolean;
    after?: Snippet;
    /** The slider's local value while it is dragged, then null (see Slider). */
    onpreview?: (value: number | null) => void;
    onchange: (value: number) => void;
  }

  let {
    label,
    value,
    min,
    max,
    unit = "",
    step = 1,
    next,
    resolution,
    scale = "lin",
    digits = 1,
    origin,
    format,
    slider = true,
    sliderMax,
    disabled = false,
    after,
    onpreview,
    onchange,
  }: Props = $props();

  const vertical = uprightFields();

  let preview = $state<number | null>(null);
  let editing = $state(false);
  let draft = $state("");

  /** Value sent by − / + that the device has not confirmed yet (see stepBy). */
  let pending = $state<number | null>(null);
  let settle: ReturnType<typeof setTimeout> | undefined;
  const shown = $derived(preview ?? pending ?? value);
  const display = (v: number) => (format ? format(v) : v.toFixed(digits));
  const text = $derived(display(shown));
  const quantize = (v: number) => snap(v, min, max, resolution);

  // − / + (held: auto-repeat) and the slider's arrow keys: `count` device steps. Steps chain
  // from the last value sent, not from `value`, which only follows once the DSP has answered;
  // the field shows that pending value until the device's value catches up.

  function stepBy(count: number) {
    if (disabled || count === 0) return;
    const direction: Direction = count > 0 ? 1 : -1;
    const from = pending ?? value;
    let target = from;
    for (let i = 0; i < Math.abs(count); i++) {
      target = next ? next(target, direction) : target + direction * step;
    }
    const q = next ? Math.min(max, Math.max(min, target)) : quantize(target);
    if (q === from) return;
    pending = q;
    clearTimeout(settle);
    settle = setTimeout(() => (pending = null), 2000); // never stay stuck on a refused value
    sender.push(q);
  }

  // A held − / + shows every step at once but sends at most every 500 ms (the latest value).
  const sender = throttleLatest((v: number) => onchange(v), 500);

  $effect(() => {
    // The device reached the value we sent: show it again.
    // (Compared as displayed: the server rounds, e.g. Hz to 2 decimals.)
    if (pending !== null && display(value) === display(pending)) pending = null;
  });

  function startEdit() {
    if (disabled) return;
    draft = shown.toFixed(digits);
    editing = true;
  }

  function commit(event: SubmitEvent) {
    event.preventDefault();
    const v = parseNumber(draft);
    if (v !== null) onchange(quantize(v));
    editing = false;
  }
</script>

{#snippet minus()}
  <button
    class="step minus"
    use:holdRepeat={{ step: () => stepBy(-1), end: () => sender.flush(), disabled }}
    {disabled}
    aria-label={t("field.down", { label })}>−</button
  >
{/snippet}

{#snippet plus()}
  <button
    class="step plus"
    use:holdRepeat={{ step: () => stepBy(1), end: () => sender.flush(), disabled }}
    {disabled}
    aria-label={t("field.up", { label })}>+</button
  >
{/snippet}

{#snippet valueBox()}
  {#if editing}
    <form onsubmit={commit} class="value">
      <!-- svelte-ignore a11y_autofocus -->
      <input
        type="text"
        inputmode="decimal"
        enterkeyhint="done"
        bind:value={draft}
        onblur={() => (editing = false)}
        onfocus={(e) => e.currentTarget.select()}
        autofocus
        aria-label={unit ? t("field.in_unit", { label, unit }) : label}
      />
    </form>
  {:else}
    <button class="value" onclick={startEdit} {disabled} aria-label={t("field.tap", { label, value: unit ? `${text} ${unit}` : text })}>
      <span class="num">{text}</span>{#if unit}<span class="unit">{unit}</span>{/if}
    </button>
  {/if}
{/snippet}

{#snippet slide()}
  <div class="slide">
    <Slider
      {value}
      {min}
      max={sliderMax ?? max}
      {scale}
      {origin}
      {vertical}
      disabled={disabled || (sliderMax !== undefined && value > sliderMax)}
      {quantize}
      {label}
      onstep={stepBy}
      onpreview={(v) => {
        preview = v;
        onpreview?.(v);
      }}
      {onchange}
    />
  </div>
{/snippet}

{#if vertical}
  <div class="vfield" class:disabled>
    <span class="label">{label}</span>
    {@render valueBox()}
    {@render plus()}
    {#if slider}{@render slide()}{/if}
    {@render minus()}
    {#if after}<div class="after">{@render after()}</div>{/if}
  </div>
{:else}
  <div class="wrap">
    <div class="field" class:disabled class:noslider={!slider}>
      <span class="label">{label}</span>
      {@render minus()}
      {@render valueBox()}
      {@render plus()}
      {#if slider}{@render slide()}{/if}
      {#if after}<div class="after">{@render after()}</div>{/if}
    </div>
  </div>
{/if}

<style>
  .wrap {
    container-type: inline-size;
  }
  .field {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 40px minmax(84px, auto) 40px;
    grid-template-areas: "label minus value plus" "slide slide slide slide" "after after after after";
    align-items: center;
    gap: 2px 6px;
    padding: 4px 0;
  }
  .label {
    grid-area: label;
    /* a long word on a 360 px phone goes on two lines instead of widening the page */
    overflow-wrap: anywhere;
    hyphens: auto;
    line-height: 1.15;
    color: var(--muted);
    font-size: 0.9rem;
  }
  .minus {
    grid-area: minus;
  }
  .plus {
    grid-area: plus;
  }
  .step {
    min-height: 36px;
    padding: 0;
    font-size: 1.1rem;
  }
  .value {
    grid-area: value;
    min-height: 36px;
    padding: 0 8px;
    font-variant-numeric: tabular-nums;
    /* A button centres its content vertically; number and unit stay on one baseline and the
       unit wraps under the number when the box is too narrow (inline blocks). */
    text-align: center;
    line-height: 1.15;
  }
  .num,
  .unit {
    display: inline-block;
  }
  .unit {
    margin-left: 3px;
    color: var(--muted);
    font-size: 0.8rem;
  }
  form.value {
    padding: 0;
  }
  form input {
    width: 84px;
    min-height: 36px;
    text-align: center;
  }
  .slide {
    grid-area: slide;
    margin: 0 -10px;
  }
  .after {
    grid-area: after;
    color: var(--muted);
    font-size: 0.8rem;
  }
  .disabled .label {
    opacity: 0.6;
  }
  /* vertical: label, value, +, slider, − in a column (Params tab) */
  .vfield {
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 4px;
    min-width: 0;
  }
  .vfield .label {
    text-align: center;
    font-size: var(--vlabel, 0.8rem);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .vfield .value {
    padding: 0 2px;
    font-size: 0.9rem;
  }
  .vfield .unit {
    margin-left: 2px;
    font-size: 0.7rem;
  }
  .vfield form input {
    width: 100%;
  }
  .vfield .slide {
    flex: 1 1 0; /* the slider takes the height left */
    min-height: var(--slide-min, 90px);
    margin: 0;
    container-type: inline-size;
    display: flex;
    justify-content: center;
  }
  /* The knob and the numbers on its right, centred together. */
  .vfield .slide :global(.slider) {
    margin-right: 14px;
  }
  /* Narrow column (a strip width set on a phone): no room for the numbers beside the knob. */
  @container (width < 58px) {
    .vfield .slide :global(.slider) {
      margin-right: 0;
    }
    .vfield .slide :global(.ticks span) {
      display: none;
    }
  }
  /* wide containers: slider on the same row. The labels share a width so that the sliders of a
     card line up; a field on its own can set --label-w. */
  @container (min-width: 460px) {
    .field:not(.noslider) {
      grid-template-columns: var(--label-w, 120px) 1fr 40px minmax(84px, auto) 40px;
      grid-template-areas: "label slide minus value plus" ". after after after after";
    }
  }
  /* narrow cards (All-in-one on a phone): room for the label */
  @container (width < 250px) {
    .field {
      grid-template-columns: minmax(0, 1fr) 34px minmax(72px, auto) 34px;
      gap: 2px 4px;
    }
    .field .label {
      font-size: 0.8rem;
    }
    .field .value {
      padding: 0 4px;
    }
  }
  /* Short screen (a phone in landscape): smaller boxes, a shorter minimum slider. */
  @media (max-height: 499px) {
    .vfield {
      gap: 3px;
    }
    .vfield .step,
    .vfield .value,
    .vfield form input {
      min-height: 30px;
    }
    .vfield .slide {
      min-height: 40px;
    }
  }
</style>
