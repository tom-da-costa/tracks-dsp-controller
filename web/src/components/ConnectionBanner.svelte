<script lang="ts">
  // Banner above every tab when a link is down: this browser ↔ the server, or the server ↔ the
  // DSP. Values on screen are then the last known ones and every control is disabled. A short
  // grace delay keeps a quick reconnection (a missed update, one lost reply) from flashing it.
  // A DSP locked with a code waits for it: the banner asks for it (full sessions only).
  // It also stays while a preset file is half-loaded (the DSP was lost during an import): the
  // outputs are then left muted, and the settings from before the import can be put back.
  import { app } from "../lib/app.svelte";
  import { t } from "../lib/i18n/index.svelte";

  const GRACE_MS = 1_500;

  const serverDown = $derived(!app.connected);
  const dspDown = $derived(app.connected && app.status !== null && app.status.status !== "online");

  let showServer = $state(false);
  let showDsp = $state(false);

  $effect(() => {
    if (!serverDown) {
      showServer = false;
      return;
    }
    const timer = setTimeout(() => (showServer = true), GRACE_MS);
    return () => clearTimeout(timer);
  });

  $effect(() => {
    if (!dspDown) {
      showDsp = false;
      return;
    }
    const timer = setTimeout(() => (showDsp = true), GRACE_MS);
    return () => clearTimeout(timer);
  });

  const locked = $derived(app.status?.status === "locked");
  let code = $state("");
  let busy = $state(false);
  let codeError = $state<string | null>(null);
  // The server's code (--dsp HOST#CODE) was refused: say so before anyone typed one.
  const shownError = $derived(
    codeError ?? (app.status?.error === "wrong DSP code" ? t("banner.dsp_code_wrong") : null),
  );

  async function unlock(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    codeError = await app.unlockDsp(code.trim());
    busy = false;
    if (codeError === null) code = "";
  }

  const interrupted = $derived(
    app.status?.status === "online" ? app.status.interrupted_import : null,
  );
  let undoing = $state(false);

  async function undoImport() {
    undoing = true;
    await app.undoImport();
    undoing = false;
  }

  const dspText = $derived.by(() => {
    switch (app.status?.status) {
      case "connecting":
        return t("banner.dsp_connecting");
      case "initialising":
        return t("banner.dsp_reading");
      case "stopped":
        return t("banner.dsp_stopped");
      default:
        return t("banner.dsp_unreachable");
    }
  });
</script>

{#if showServer}
  <div class="banner server" role="alert">
    <span class="tag">{t("banner.server_tag")}</span>
    <span class="text">
      <strong>
        {app.retries > 1 ? t("banner.server_attempt", { n: app.retries }) : t("banner.server")}
      </strong>
      <span class="muted">{t("banner.stale")}</span>
    </span>
    <button onclick={() => app.reconnectNow()}>{t("banner.retry")}</button>
  </div>
{:else if showDsp && locked}
  <div class="banner dsp" role="alert">
    <span class="tag">DSP</span>
    <span class="text">
      <strong>{t("banner.dsp_locked")}</strong>
      <span class="hint">
        {app.viewOnly ? t("banner.dsp_locked_read_only") : t("banner.dsp_code_hint")}
      </span>
      {#if shownError}<strong class="error">{shownError}</strong>{/if}
    </span>
    {#if !app.viewOnly}
      <form class="code" onsubmit={unlock}>
        <input
          type="text"
          bind:value={code}
          maxlength="4"
          autocomplete="off"
          autocapitalize="characters"
          spellcheck="false"
          aria-label={t("banner.dsp_code_label")}
          placeholder={t("banner.dsp_code_label")}
        />
        <button type="submit" disabled={busy || code.trim().length !== 4}>
          {t("banner.dsp_unlock")}
        </button>
      </form>
    {/if}
  </div>
{:else if showDsp}
  <div class="banner dsp" role="alert" title={app.status?.error ?? undefined}>
    <span class="tag">DSP</span>
    <span class="text">
      <strong>{dspText}</strong>
      <span class="muted">{t("banner.stale")}</span>
    </span>
  </div>
{:else if app.connected && interrupted}
  <div class="banner dsp" role="alert">
    <span class="tag">DSP</span>
    <span class="text">
      <strong>{t("banner.import_interrupted", { name: interrupted })}</strong>
      <span class="hint">{t("banner.import_hint")}</span>
    </span>
    {#if !app.viewOnly}
      <span class="actions">
        <button class="primary" disabled={app.readOnly || undoing} onclick={undoImport}>
          {undoing ? t("banner.import_undoing") : t("banner.import_undo")}
        </button>
        <button
          disabled={app.readOnly || undoing}
          onclick={() => void app.run({ type: "import.keep" })}
        >
          {t("banner.import_keep")}
        </button>
      </span>
    {/if}
  </div>
{/if}

<style>
  .banner {
    --c: var(--danger);
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 10px;
    padding: 6px 12px;
    background: color-mix(in srgb, var(--c) 18%, var(--panel));
    border-bottom: 2px solid var(--c);
    font-size: 0.9rem;
  }
  .banner.dsp {
    --c: var(--warn);
  }
  .tag {
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--c);
    color: #000;
    font-size: 0.75rem;
    font-weight: 700;
  }
  .text {
    flex: 1 1 16rem;
    min-width: 0;
  }
  .muted {
    white-space: nowrap;
  }
  button {
    min-height: 34px;
    padding: 0 10px;
  }
  .hint {
    color: var(--muted);
  }
  .error {
    color: var(--danger);
    margin-left: 6px;
  }
  .code,
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .code input {
    width: 7.5rem;
    min-height: 34px;
    font-family: monospace;
    font-size: 1rem;
    letter-spacing: 0.15em;
    text-transform: uppercase;
  }
</style>
