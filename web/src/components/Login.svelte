<script lang="ts">
  import { LoginError } from "../lib/api";
  import { app } from "../lib/app.svelte";
  import {
    backend,
    blockedAsMixedContent,
    label,
    normalise,
    recentBackends,
    setBackend,
  } from "../lib/backend";
  import * as direct from "../lib/direct";
  import { i18n, LANG_NAMES, LANGS, t, type Lang } from "../lib/i18n/index.svelte";

  let pin = $state("");
  let name = $state(localStorageGet("dsp408.name"));
  // The server to log in to: the one that served this page, or the last one chosen (an app
  // embedding the UI picks it here).
  let server = $state(label(backend()));
  const recent = recentBackends().map(label);
  // The failed login, in words when shown (follows a change of language).
  let failure = $state<LoginError | "unreachable" | "bad_server" | "mixed_content" | null>(null);
  const error = $derived(
    failure === null
      ? ""
      : failure === "unreachable"
        ? t("error.unreachable")
        : failure === "bad_server"
          ? t("login.server_invalid")
          : failure === "mixed_content"
            ? t("login.server_mixed")
            : app.errorText({ error: failure.code, message: failure.message, owner: failure.owner }),
  );
  // Why the login is shown: "Disconnected by <master>" when kicked (the server's close reason).
  const notice = $derived.by(() => {
    const kicked = /^Disconnected by (.+)$/.exec(app.loginNotice);
    return kicked ? t("login.kicked", { name: kicked[1] ?? "" }) : app.loginNotice;
  });
  let busy = $state(false);
  // The login in progress, aborted by Cancel or by editing the server (a wrong address may not
  // answer at all: the request also gives up on its own, api.REQUEST_TIMEOUT_MS).
  let attempt: AbortController | null = null;

  function cancel() {
    attempt?.abort();
    attempt = null;
    busy = false;
  }

  function localStorageGet(key: string): string {
    try {
      return localStorage.getItem(key) ?? "";
    } catch {
      return "";
    }
  }

  let starting = $state(false);
  async function startDirect() {
    starting = true;
    app.loginNotice = (await app.startDirect()) ?? "";
    starting = false;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    failure = null;
    app.loginNotice = "";
    const origin = normalise(server);
    if (origin === null || blockedAsMixedContent(origin)) {
      failure = origin === null ? "bad_server" : "mixed_content";
      busy = false;
      return;
    }
    setBackend(origin);
    server = label(origin);
    const mine = new AbortController();
    attempt = mine;
    try {
      try {
        localStorage.setItem("dsp408.name", name);
      } catch {
        /* private mode: the name is just not remembered */
      }
      await app.login(pin, name.trim(), mine.signal);
    } catch (exc) {
      if (attempt !== mine) return; // cancelled: nothing to report
      failure = exc instanceof LoginError ? exc : "unreachable";
      pin = "";
    } finally {
      if (attempt === mine) {
        attempt = null;
        busy = false;
      }
    }
  }
</script>

<main>
  <form class="card" onsubmit={submit}>
    <h1>t.racks DSP controller</h1>
    <label class="lang">
      <span class="muted">{t("common.language")}</span>
      <select value={i18n.lang} onchange={(e) => i18n.set(e.currentTarget.value as Lang)}>
        {#each LANGS as code (code)}<option value={code}>{LANG_NAMES[code]}</option>{/each}
      </select>
    </label>
    {#if direct.available()}
      <button type="button" class="primary" disabled={busy || starting} onclick={startDirect}>
        {starting ? t("direct.starting") : t("direct.button")}
      </button>
      <p class="muted hint">{t("direct.hint")}</p>
      <hr />
    {/if}
    <label>
      {t("login.server")}
      <input
        type="text"
        inputmode="url"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        placeholder="192.168.1.20:8080"
        list="login-servers"
        bind:value={server}
        oninput={() => {
          if (busy) cancel();
        }}
        required
      />
      <datalist id="login-servers">
        {#each recent as entry (entry)}<option value={entry}></option>{/each}
      </datalist>
    </label>
    <label>
      {t("login.code")}
      <input
        type="password"
        inputmode="numeric"
        autocomplete="current-password"
        bind:value={pin}
        required
      />
    </label>
    <label>
      <span>{t("login.name")} <span class="muted">{t("common.optional")}</span></span>
      <input type="text" maxlength="32" placeholder={t("login.name_placeholder")} bind:value={name} />
    </label>
    {#if notice}<p class="notice" role="status">{notice}</p>{/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    {#if busy}
      <p class="muted connecting" role="status">{t("app.connecting")}</p>
      <button type="button" onclick={cancel}>{t("common.cancel")}</button>
    {:else}
      <button class="primary" type="submit" disabled={!pin || !server.trim()}>{t("login.connect")}</button>
    {/if}
  </form>
</main>

<style>
  .notice {
    margin: 0;
    padding: 8px 10px;
    border-radius: 8px;
    background: color-mix(in srgb, var(--warn) 18%, var(--panel));
    border-left: 3px solid var(--warn);
  }
  main {
    min-height: 100%;
    display: grid;
    place-items: center;
    padding: 16px;
  }
  form {
    width: min(360px, 100%);
    display: grid;
    gap: 14px;
  }
  h1 {
    margin: 0;
    font-size: 1.4rem;
  }
  label {
    display: grid;
    gap: 6px;
  }
  .lang {
    grid-template-columns: auto 1fr;
    align-items: center;
    gap: 10px;
  }
  .error {
    color: var(--danger);
    margin: 0;
  }
  .connecting,
  .hint {
    margin: 0;
  }
  hr {
    width: 100%;
    margin: 0;
    border: 0;
    border-top: 1px solid var(--line, currentColor);
    opacity: 0.4;
  }
</style>
