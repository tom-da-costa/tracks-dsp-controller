<script lang="ts">
  // Bottom of the DSP list: a button that opens a form to add a DSP to the server while it runs
  // (its address; name, model and code are optional), or a demo one, simulated by the server.
  // The server forgets it when it restarts.
  // Standalone (NoDsp): the form alone, always open.
  import { app } from "../lib/app.svelte";
  import { t } from "../lib/i18n/index.svelte";
  import PositionSwitch from "./PositionSwitch.svelte";

  interface Props {
    onadded?: () => void;
    standalone?: boolean;
  }

  let { onadded, standalone = false }: Props = $props();
  let open = $state(false);
  let busy = $state(false);
  let error = $state<string | null>(null);
  let kind = $state("real");
  const demo = $derived(kind === "demo");
  let address = $state("");
  let name = $state("");
  let model = $state("auto");
  let demoModel = $state("408"); // nothing to detect: the model to simulate
  let code = $state("");

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    error = await app.addDsp({
      address: demo ? "demo" : address.trim(),
      name: name.trim(),
      model: demo ? demoModel : model,
      code: demo ? "" : code.trim(),
    });
    busy = false;
    if (error === null) onadded?.();
  }

  function focus(node: HTMLElement) {
    if (!standalone) node.focus(); // not unasked: a phone would open its keyboard
  }
</script>

{#snippet models()}
  <option value="408">DSP 408</option>
  <option value="206">DSP 206</option>
  <option value="204">DSP 204</option>
{/snippet}

{#snippet refused()}
  {#if app.lockedByOther}
    <p class="muted">{t("error.locked", { name: app.lock?.owner_name ?? "" })}</p>
  {:else if app.otherMaster}
    <p class="muted">{t("error.master_taken", { name: app.master?.owner_name ?? "" })}</p>
  {/if}
{/snippet}

{#if !open && !standalone}
  <button class="add" disabled={!app.canManageDsps} onclick={() => (open = true)}>
    + {t("dsp.add")}
  </button>
  {@render refused()}
{:else}
  <form onsubmit={submit}>
    <PositionSwitch
      items={[
        { key: "real", label: t("dsp.kind_real") },
        { key: "demo", label: t("dsp.kind_demo") },
      ]}
      selected={kind}
      onselect={(key) => {
        kind = key;
        error = null;
      }}
      label={t("dsp.add")}
    />
    {#if demo}
      <p class="muted">{t("dsp.demo_hint")}</p>
    {:else}
      <label>
        <span>{t("dsp.address")}</span>
        <input
          type="text"
          bind:value={address}
          placeholder="192.168.1.50"
          autocomplete="off"
          autocapitalize="off"
          spellcheck="false"
          required
          use:focus
        />
      </label>
      <p class="muted">{t("dsp.address_hint")}</p>
    {/if}
    <label>
      <span>{t("dsp.name")} <span class="muted">{t("common.optional")}</span></span>
      <input
        type="text"
        bind:value={name}
        maxlength="24"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
      />
    </label>
    <p class="muted">{t("dsp.name_hint")}</p>
    {#if demo}
      <label>
        <span>{t("dsp.model")}</span>
        <select bind:value={demoModel}>{@render models()}</select>
      </label>
    {:else}
      <div class="pair">
        <label>
          <span>{t("dsp.model")}</span>
          <select bind:value={model}>
            <option value="auto">{t("dsp.model_auto")}</option>
            {@render models()}
          </select>
        </label>
        <label>
          <span>{t("banner.dsp_code_label")} <span class="muted">{t("common.optional")}</span></span>
          <input
            type="text"
            bind:value={code}
            maxlength="4"
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
          />
        </label>
      </div>
    {/if}
    <p class="muted">{t("dsp.forgotten")}</p>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    {@render refused()}
    <div class="actions">
      {#if !standalone}
        <button type="button" onclick={() => (open = false)}>{t("common.cancel")}</button>
      {/if}
      <button type="submit" class="primary" disabled={busy || !(demo || address.trim()) || !app.canManageDsps}>
        {t("dsp.add")}
      </button>
    </div>
  </form>
{/if}

<style>
  .add {
    width: 100%;
    margin-top: 8px;
    border-style: dashed;
  }
  form {
    display: grid;
    gap: 6px;
    margin-top: 8px;
    padding: 10px 8px 4px;
    border-top: 1px solid var(--line);
  }
  label {
    display: grid;
    gap: 4px;
    align-content: end;
    min-width: 0;
    font-size: 0.85rem;
  }
  input,
  select {
    font-size: 1rem; /* iOS zooms in on smaller fields */
  }
  .pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  p {
    margin: 0 0 4px;
    font-size: 0.8rem;
  }
  .add + p {
    margin: 6px 8px;
  }
  .error {
    color: var(--danger);
    font-weight: 600;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
</style>
