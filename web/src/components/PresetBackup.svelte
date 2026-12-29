<script lang="ts">
  // Backup of every preset stored in the DSP to one file, and its restore.
  import { app } from "../lib/app.svelte";
  import { t, tn } from "../lib/i18n/index.svelte";
  import { BACKUP_MAX_BYTES, download, fromBase64, slotLabel, toBase64 } from "../lib/presetfile";
  import type { ResultMessage } from "../lib/types";

  let picker = $state<HTMLInputElement>();
  let restoring = $state<{
    file: string;
    data: string; // base64
    presets: NonNullable<ResultMessage["presets"]>;
  } | null>(null);
  let chosen = $state<number[]>([]);
  // Kept in the app: it goes on when another page is opened.
  const progress = $derived(app.progress);
  const names = $derived(new Map(app.device?.presets.map((p) => [p.slot, p.name])));
  const usable = $derived(restoring?.presets.filter((p) => p.error === null) ?? []);
  const unverified = $derived(!app.verified("preset_backup") && !app.hello?.experimental);

  async function backup() {
    app.progress = { what: "backup", done: 0, total: app.hello?.profile.preset_count ?? 0 };
    const result = await app.call({ type: "presets.backup" });
    app.progress = null;
    if (!result.ok || !result.data || !result.filename) return;
    download(fromBase64(result.data), result.filename);
    app.toast(t("presets.exported", { file: result.filename }));
    for (const note of result.notes ?? []) app.toast(note, "error", 10_000);
  }

  async function pickFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = ""; // the same file can be picked again
    if (!file) return;
    if (file.size > BACKUP_MAX_BYTES) {
      app.toast(`${file.name}: ${t("presets.backup_too_large")}`, "error");
      return;
    }
    const data = toBase64(new Uint8Array(await file.arrayBuffer()));
    const result = await app.call({ type: "presets.check", data });
    if (!result.ok || !result.presets) return;
    restoring = { file: file.name, data, presets: result.presets };
    chosen = usable.map((p) => p.slot);
  }

  async function restore(event: SubmitEvent) {
    event.preventDefault();
    if (restoring === null || chosen.length === 0) return;
    const file = restoring;
    const slots = [...chosen];
    // It can last minutes: the dialog must not cover the page (the Mute all) meanwhile.
    restoring = null;
    app.progress = { what: "restore", done: 0, total: slots.length };
    const result = await app.call({ type: "presets.restore", data: file.data, slots });
    app.progress = null;
    if (!result.ok) {
      restoring = file; // to try again
      return;
    }
    app.toast(tn("presets.restored", slots.length));
    for (const note of result.notes ?? []) app.toast(note, "error", 10_000);
  }
</script>

<div class="files">
  <button disabled={!app.editable("preset_backup") || progress !== null} onclick={backup}
    >{progress?.what === "backup"
      ? t("presets.backing_up", { ...progress })
      : t("presets.backup")}</button
  >
  <button
    disabled={!app.editable("preset_restore") || progress !== null}
    onclick={() => picker?.click()}
    >{progress?.what === "restore"
      ? t("presets.restoring", { ...progress })
      : t("presets.restore")}</button
  >
  <input bind:this={picker} type="file" accept=".zip" hidden onchange={pickFile} />
</div>
<p class="muted hint">
  {t("presets.backup_help")}
  {#if unverified}{t("error.experimental")}{/if}
</p>

{#if restoring !== null}
  <div class="backdrop" role="presentation" onclick={() => (restoring = null)}></div>
  <form class="card dialog" onsubmit={restore}>
    <h2>{t("presets.restore_title")}</h2>
    <p class="muted">{t("presets.restore_help", { file: restoring.file })}</p>
    <div class="pick">
      <button type="button" onclick={() => (chosen = usable.map((p) => p.slot))}
        >{t("presets.check_all")}</button
      >
      <button type="button" onclick={() => (chosen = [])}>{t("presets.check_none")}</button>
    </div>
    <ul>
      {#each restoring.presets as preset (preset.slot)}
        <li>
          <label>
            <input
              type="checkbox"
              value={preset.slot}
              bind:group={chosen}
              disabled={preset.error !== null}
            />
            <span class="slot">{slotLabel(preset.slot)}</span>
            <span class="names">
              <span class="muted">{names.get(preset.slot) ?? "?"} →</span>
              {preset.name || "?"}
              {#if preset.error}<span class="error">{preset.error}</span>{/if}
            </span>
          </label>
        </li>
      {/each}
    </ul>
    <div class="actions">
      <button type="button" onclick={() => (restoring = null)}>{t("common.cancel")}</button>
      <button
        class="primary"
        type="submit"
        disabled={chosen.length === 0 || !app.editable("preset_restore")}
        >{tn("presets.restore_n", chosen.length)}</button
      >
    </div>
  </form>
{/if}

<style>
  .files {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;
  }
  .files button,
  .pick button {
    padding: 0 12px;
  }
  .hint {
    margin: 8px 0 0;
    font-size: 0.85em;
  }
  .backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.6);
    z-index: 10;
  }
  .dialog {
    position: fixed;
    z-index: 11;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(420px, calc(100% - 24px));
    max-height: calc(100% - 24px);
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .dialog p {
    margin: 0;
    overflow-wrap: anywhere;
  }
  .pick,
  .actions {
    display: flex;
    gap: 8px;
  }
  .actions {
    justify-content: flex-end;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    overflow-y: auto;
    min-height: 80px;
  }
  li {
    border-bottom: 1px solid var(--line);
  }
  li:last-child {
    border-bottom: none;
  }
  label {
    display: grid;
    grid-template-columns: 24px 2.6em minmax(0, 1fr);
    gap: 8px;
    align-items: center;
    min-height: 44px;
  }
  label input {
    width: 20px;
    height: 20px;
    margin: 0;
  }
  .slot {
    font-variant-numeric: tabular-nums;
    color: var(--muted);
  }
  .names {
    overflow-wrap: anywhere;
  }
  .error {
    display: block;
    color: var(--danger);
    font-size: 0.85em;
  }
</style>
