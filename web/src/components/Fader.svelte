<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  import {
    dbToPos,
    formatDb,
    GAIN_MAX,
    GAIN_MIN,
    gainStep,
    posToDb,
    quantizeGain,
  } from "../lib/scale";
  import { holdRepeat } from "../lib/repeat";
  import { throttleLatest } from "../lib/throttle";
  import { faderTicks } from "../lib/ticks";
  import Ticks from "./Ticks.svelte";

  interface Props {
    value: number;
    disabled?: boolean;
    label: string;
    onchange: (db: number) => void;
  }

  let { value, disabled = false, label, onchange }: Props = $props();

  let track: HTMLDivElement | undefined = $state();
  let height = $state(0);
  let dragging = $state(false);
  let local = $state(0);
  let editing = $state(false);
  let draft = $state("");

  // While dragging, show the local value; after a drag or − / +, the value sent until the DSP
  // has it (following the server's answers to the drag would replay the movement); otherwise
  // follow the server.
  let pending = $state<number | null>(null);
  let settle: ReturnType<typeof setTimeout> | undefined;
  const shown = $derived(dragging ? local : (pending ?? value));
  $effect(() => {
    if (pending !== null && Math.abs(value - pending) < 0.05) pending = null;
  });
  const sender = throttleLatest((db: number) => onchange(db), 50);

  function fromPointer(clientY: number): number {
    if (!track) return value;
    const rect = track.getBoundingClientRect();
    return quantizeGain(posToDb(1 - (clientY - rect.top) / rect.height));
  }

  function down(event: PointerEvent) {
    if (disabled) return;
    event.preventDefault();
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    clearTimeout(settle);
    local = pending ?? value;
    pending = null;
    dragging = true;
  }

  function move(event: PointerEvent) {
    if (!dragging) return;
    const db = fromPointer(event.clientY);
    if (db !== local) {
      local = db;
      sender.push(db);
    }
  }

  function up() {
    if (!dragging) return;
    sender.flush();
    dragging = false;
    if (Math.abs(value - local) < 0.05) return;
    pending = local;
    clearTimeout(settle);
    settle = setTimeout(() => (pending = null), 2000);
  }

  /** Move by `count` device steps (0.1 dB, or 0.5 dB below -20 dB), chaining from the last
   * value sent so that a held button does not wait for the DSP's answer. */
  function nudge(count: number) {
    if (disabled) return;
    const from = pending ?? value;
    let db = from;
    for (let i = 0; i < Math.abs(count); i++) db = gainStep(db, count > 0 ? 1 : -1);
    if (db === from) return;
    pending = db;
    clearTimeout(settle);
    settle = setTimeout(() => (pending = null), 2000);
    stepSender.push(db);
  }

  // A held − / + shows every step at once but sends at most every 500 ms (the latest value).
  const stepSender = throttleLatest((db: number) => onchange(db), 500);

  function key(event: KeyboardEvent) {
    const steps: Record<string, number> = { ArrowUp: 1, ArrowDown: -1, PageUp: 10, PageDown: -10 };
    const step = steps[event.key];
    if (step !== undefined) {
      event.preventDefault();
      nudge(step);
    }
  }

  function startEdit() {
    if (disabled) return;
    draft = shown.toFixed(1);
    editing = true;
  }

  function commitEdit(event: SubmitEvent) {
    event.preventDefault();
    const db = Number(draft.replace(",", "."));
    if (Number.isFinite(db)) onchange(quantizeGain(Math.min(GAIN_MAX, Math.max(GAIN_MIN, db))));
    editing = false;
  }
</script>

<div class="fader" class:disabled>
  {#if editing}
    <form onsubmit={commitEdit}>
      <!-- svelte-ignore a11y_autofocus -->
      <input
        type="text"
        inputmode="decimal"
        bind:value={draft}
        onblur={() => (editing = false)}
        onfocus={(e) => e.currentTarget.select()}
        autofocus
        aria-label={t("fader.typing", { label })}
      />
    </form>
  {:else}
    <button class="value" onclick={startEdit} {disabled} aria-label={t("fader.tap", { label })}>
      {formatDb(shown)}
    </button>
  {/if}
  <button
    class="step"
    use:holdRepeat={{ step: () => nudge(1), end: () => stepSender.flush(), disabled }}
    {disabled}
    aria-label={t("field.up", { label: t("param.gain") })}>+</button
  >
  <div class="track" bind:this={track} bind:clientHeight={height}>
    <Ticks ticks={faderTicks(height)} vertical />
    <div class="unity" style:bottom={`${dbToPos(0) * 100}%`}></div>
    <div
      class="knob"
      class:active={dragging}
      style:bottom={`calc(${dbToPos(shown) * 100}% - 14px)`}
      role="slider"
      tabindex={disabled ? -1 : 0}
      aria-label={`${label} gain`}
      aria-valuemin={GAIN_MIN}
      aria-valuemax={GAIN_MAX}
      aria-valuenow={shown}
      aria-disabled={disabled}
      onpointerdown={down}
      onpointermove={move}
      onpointerup={up}
      onpointercancel={up}
      onkeydown={key}
    ></div>
  </div>
  <button
    class="step"
    use:holdRepeat={{ step: () => nudge(-1), end: () => stepSender.flush(), disabled }}
    {disabled}
    aria-label={t("field.down", { label: t("param.gain") })}>−</button
  >
</div>

<style>
  .fader {
    /* Narrows with its strip down to the knob's width: the boxes above and below follow. */
    min-width: 40px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    height: 100%;
  }
  .value {
    min-height: 32px;
    width: 54px;
    max-width: 100%;
    padding: 0;
    font-variant-numeric: tabular-nums;
    font-size: 0.85rem;
  }
  form {
    max-width: 100%;
  }
  form input {
    width: 54px;
    max-width: 100%;
    min-height: 32px;
    text-align: center;
    padding: 0 4px;
  }
  .step {
    min-height: 32px;
    width: 40px;
    max-width: 100%;
    padding: 0;
  }
  .track {
    position: relative;
    flex: 1;
    width: 6px;
    min-height: 120px;
    border-radius: 3px;
    background: #0b0c0f;
    margin: 14px 0;
    --knob: 20px; /* half the knob and a gap: where the numbers start (Ticks) */
  }
  .unity {
    position: absolute;
    left: -8px;
    right: -8px;
    height: 1px;
    background: var(--muted);
  }
  .knob {
    position: absolute;
    left: 50%;
    width: 36px;
    height: 28px;
    margin-left: -18px;
    border-radius: 6px;
    background: linear-gradient(#4a505c, #2d323b);
    border: 1px solid #5d6573;
    box-shadow: inset 0 -2px 0 rgba(0, 0, 0, 0.35);
    touch-action: none;
    cursor: grab;
  }
  .knob::after {
    content: "";
    position: absolute;
    left: 6px;
    right: 6px;
    top: 13px;
    height: 2px;
    background: var(--accent);
  }
  .knob.active {
    cursor: grabbing;
    border-color: var(--accent);
  }
  .disabled .knob {
    opacity: 0.5;
    cursor: not-allowed;
  }
  /* Short screen (a phone in landscape): smaller boxes, a shorter minimum track. */
  @media (max-height: 499px) {
    .fader {
      gap: 3px;
    }
    .value,
    form input,
    .step {
      min-height: 28px;
    }
    .track {
      min-height: 32px;
    }
  }
  /* No room for the numbers beside the knob: the marks only. */
  @container (width < 104px) {
    .track :global(.ticks span) {
      display: none;
    }
  }
  /* Very narrow strip (LiveStrip, Strip are containers, content box under 70 px): a thinner
     knob, still dragged only from itself. */
  @container (width < 70px) {
    .fader {
      min-width: 26px;
    }
    .knob {
      width: 26px;
      margin-left: -13px;
    }
    .knob::after {
      left: 4px;
      right: 4px;
    }
    .value {
      font-size: 0.7rem;
    }
  }
</style>
