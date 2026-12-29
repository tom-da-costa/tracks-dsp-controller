<script lang="ts">
  // Bottom of the tab rail: who I am (tap: Settings), the read-only access if this is one, and
  // the screen lock (lock / unlock: this browser becomes read-only, the screen stays readable;
  // unlocking asks for the access code).
  import { app } from "../lib/app.svelte";
  import { t } from "../lib/i18n/index.svelte";
  import { nav } from "../lib/nav.svelte";
  import UnlockScreen from "./UnlockScreen.svelte";

  interface Props {
    expanded: boolean;
    onpick?: () => void; // called after a tap that navigates (folds the rail on a phone)
  }

  let { expanded, onpick }: Props = $props();

  const me = $derived(app.me?.name ?? "");
  let unlocking = $state(false);

  function toggleScreen() {
    if (app.screenLocked) unlocking = true;
    else void app.lockScreen();
  }

  function openSettings() {
    nav.select("settings");
    onpick?.();
  }
</script>

<div class="block" class:expanded>
  <button class="me" onclick={openSettings} disabled={app.screenLocked} title={t("rail.you_are", { name: me })}>
    <span class="icon" aria-hidden="true">👤</span>
    <span class="name">{me}</span>
  </button>

  {#if app.viewOnly}
    <div class="other" title={t("rail.read_only_title")}>
      <span class="icon">👁</span>
      <span class="text">{t("rail.read_only")}</span>
    </div>
  {/if}
  <button
    class="screen"
    class:locked={app.screenLocked}
    onclick={toggleScreen}
    disabled={!app.connected}
    title={app.screenLocked ? t("rail.unlock_title") : t("rail.lock_title")}
  >
    <span class="icon">🔒</span>
    <span class="text">{app.screenLocked ? t("rail.unlock") : t("rail.lock")}</span>
  </button>
  {#if unlocking && app.screenLocked}<UnlockScreen onclose={() => (unlocking = false)} />{/if}
</div>

<style>
  .block {
    display: grid;
    gap: 2px;
    margin-top: auto; /* bottom of the rail */
    padding-top: 6px;
    border-top: 1px solid var(--line);
  }
  button,
  .other {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 52px;
    margin: 0 6px;
    padding: 0 6px;
    border: none;
    border-radius: 8px;
    background: none;
    text-align: left;
    white-space: nowrap;
    min-width: 0;
  }
  .me {
    min-height: 36px;
    color: var(--muted);
    font-size: 0.85rem;
  }
  .icon {
    flex: 0 0 32px;
    display: grid;
    justify-items: center;
    gap: 2px;
    font-size: 1.15rem;
    line-height: 1;
  }
  .me .icon {
    font-size: 0.95rem;
  }
  .name,
  .text {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* Folded: the name is shown small under the icon instead of beside it. */
  .block:not(.expanded) .me {
    flex-direction: column;
    justify-content: center;
    gap: 2px;
    padding: 4px 0;
  }
  .block:not(.expanded) .name {
    max-width: 44px;
    font-size: 0.6rem;
    text-align: center;
  }
  .text {
    opacity: 0;
    transition: opacity 0.1s;
  }
  .expanded .text {
    opacity: 1;
  }
  .screen.locked {
    background: var(--danger);
    color: #fff;
  }
  .other {
    color: var(--warn);
  }
</style>
