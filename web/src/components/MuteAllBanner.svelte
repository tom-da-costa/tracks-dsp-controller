<script lang="ts">
  // After a Mute all, for every client, until the inputs it turned off are back on (from here or
  // one by one) or another preset is loaded. Turning them back on needs control, like any change.
  import { app } from "../lib/app.svelte";
  import { i18n, t, th, type TextKey } from "../lib/i18n/index.svelte";
  import { muteReach, waitingDsps, type MuteReach } from "../lib/mute";

  const TEXTS: Record<NonNullable<MuteReach>, TextKey> = {
    all: "mute.all",
    partly: "mute.partly",
    asked: "mute.asked",
  };

  const reach = $derived(muteReach(app.muteAll, app.devices.length));
  const waiting = $derived(waitingDsps(app.muteAll));
  const time = $derived(
    new Date((app.muteAll?.at ?? 0) * 1000).toLocaleTimeString(i18n.html, {
      hour: "2-digit",
      minute: "2-digit",
    }),
  );
  const mayRestore = $derived(app.connected && !app.lockedByOther && !app.screenLocked);
  let busy = $state(false);

  async function restore() {
    if (!confirm(t("mute.restore_confirm"))) return;
    busy = true;
    await app.run({ type: "mute_all.restore" });
    busy = false;
  }
</script>

{#if reach}
  <div class="banner" role="alert">
    <span aria-hidden="true">🔇</span>
    <span class="text">
      <span>{@html th(TEXTS[reach], { name: app.muteAll?.by ?? "", time })}</span>
      {#if waiting.length > 0}
        <span class="waiting">{t("mute.waiting", { dsps: waiting.join(", ") })}</span>
      {/if}
    </span>
    {#if !app.viewOnly}
      <button onclick={restore} disabled={!mayRestore || busy} title={t("mute.restore_title")}
        >{t("mute.restore")}</button
      >
    {/if}
  </div>
{/if}

<style>
  .banner {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 10px;
    padding: 6px 12px;
    background: color-mix(in srgb, var(--danger) 22%, var(--panel));
    border-bottom: 2px solid var(--danger);
    font-size: 0.9rem;
  }
  .text {
    flex: 1 1 14rem;
    display: grid;
    gap: 2px;
    min-width: 0;
  }
  .waiting {
    color: var(--warn);
  }
  button {
    min-height: 34px;
    padding: 0 10px;
  }
</style>
