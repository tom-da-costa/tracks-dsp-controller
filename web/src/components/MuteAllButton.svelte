<script lang="ts">
  // Mute all (issue #72), at the bottom of the tab rail, in sight even when the rail scrolls.
  // Held for half a second (a bar fills it up), it mutes every input of every DSP, whoever has
  // control. It never unmutes: two people pressing it at once must not cancel each other out;
  // the banner (MuteAllBanner) turns the inputs back on.
  import { app } from "../lib/app.svelte";
  import { t } from "../lib/i18n/index.svelte";
  import { MUTE_HOLD_MS } from "../lib/mute";

  let { expanded }: { expanded: boolean } = $props();

  let timer = $state<ReturnType<typeof setTimeout> | null>(null);
  const holding = $derived(timer !== null);

  function begin() {
    cancel();
    timer = setTimeout(fire, MUTE_HOLD_MS);
  }

  function cancel() {
    if (timer !== null) clearTimeout(timer);
    timer = null;
  }

  /** Let go: too early, say what to do. */
  function release() {
    if (timer !== null) app.toast(t("mute.hold"));
    cancel();
  }

  function fire() {
    timer = null;
    navigator.vibrate?.(80);
    void app.run({ type: "mute_all" }); // the banner tells how far it went
  }

  function pointerdown(e: PointerEvent) {
    if (e.button !== 0) return;
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    begin();
  }

  const isKey = (e: KeyboardEvent) => e.key === "Enter" || e.key === " ";

  function keydown(e: KeyboardEvent) {
    if (!isKey(e)) return;
    e.preventDefault();
    if (!e.repeat) begin();
  }

  function keyup(e: KeyboardEvent) {
    if (isKey(e)) release();
  }
</script>

<button
  class="mute-all"
  class:expanded
  class:holding
  class:on={app.muteAll?.active}
  style:--hold="{MUTE_HOLD_MS}ms"
  disabled={!app.connected || app.screenLocked}
  title={t("mute.title")}
  onpointerdown={pointerdown}
  onpointerup={release}
  onpointercancel={cancel}
  onkeydown={keydown}
  onkeyup={keyup}
  onblur={cancel}
  oncontextmenu={(e) => e.preventDefault()}
>
  <span class="icon" aria-hidden="true">🔇</span>
  <span class="name">{t("mute.button")}</span>
</button>

<style>
  .mute-all {
    position: sticky;
    bottom: 4px;
    flex: none;
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
    min-height: 52px;
    margin: 4px 4px 0;
    padding: 0 6px;
    overflow: hidden;
    border: 2px solid var(--danger);
    border-radius: 8px;
    background: var(--panel);
    box-shadow: 0 0 0 4px var(--panel); /* over what scrolls under it */
    color: var(--danger);
    text-align: left;
    touch-action: none;
    user-select: none;
    -webkit-user-select: none;
    -webkit-touch-callout: none;
  }
  /* The hold: a bar fills the button; letting go earlier empties it at once. */
  .mute-all::before {
    content: "";
    position: absolute;
    inset: 0;
    background: var(--danger);
    transform: scaleX(0);
    transform-origin: left;
  }
  .holding::before {
    transform: scaleX(1);
    transition: transform var(--hold) linear;
  }
  .on {
    background: var(--danger);
  }
  .holding,
  .on {
    color: #fff;
  }
  .icon,
  .name {
    position: relative; /* above the bar */
  }
  .icon {
    flex: 0 0 28px;
    font-size: 1.15rem;
    line-height: 1;
    text-align: center;
  }
  .name {
    min-width: 0;
    font-weight: 700;
  }
  /* Folded: the name is small, under the icon. */
  .mute-all:not(.expanded) {
    flex-direction: column;
    justify-content: center;
    gap: 3px;
    padding: 4px 0;
  }
  .mute-all:not(.expanded) .icon {
    flex: none;
  }
  .mute-all:not(.expanded) .name {
    max-width: 100%;
    font-size: 0.6rem;
    line-height: 1.1;
    text-align: center;
    overflow-wrap: anywhere;
  }
</style>
