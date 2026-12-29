<script lang="ts">
  import { onMount } from "svelte";
  import AllInOne from "./components/AllInOne.svelte";
  import ConnectionBanner from "./components/ConnectionBanner.svelte";
  import ChannelsView from "./components/ChannelsView.svelte";
  import ShutdownScreen from "./components/ShutdownScreen.svelte";
  import Help from "./components/Help.svelte";
  import LimiterCalc from "./components/LimiterCalc.svelte";
  import LiveView from "./components/LiveView.svelte";
  import Login from "./components/Login.svelte";
  import NoDsp from "./components/NoDsp.svelte";
  import ParamView from "./components/ParamView.svelte";
  import Presets from "./components/Presets.svelte";
  import Settings from "./components/Settings.svelte";
  import SubTabIcon from "./components/SubTabIcon.svelte";
  import Toasts from "./components/Toasts.svelte";
  import TooLoud from "./components/TooLoud.svelte";
  import MuteAllBanner from "./components/MuteAllBanner.svelte";
  import MuteAllButton from "./components/MuteAllButton.svelte";
  import RailLock from "./components/RailLock.svelte";
  import RailStatus from "./components/RailStatus.svelte";
  import { app } from "./lib/app.svelte";
  import { browserFullscreenMode } from "./lib/fullscreen";
  import { t, type TextKey } from "./lib/i18n/index.svelte";
  import { isMenu, nav, PARAMS, TABS, TOOLS, type Menu, type Param, type Tab, type Tool } from "./lib/nav.svelte";

  // The tab rail is always on the left; expanded it shows the labels (remembered per browser).
  const RAIL_KEY = "dsp408.rail.expanded";
  let expanded = $state(readExpanded());

  function readExpanded(): boolean {
    try {
      return localStorage.getItem(RAIL_KEY) === "1";
    } catch {
      return false;
    }
  }

  function toggleRail() {
    expanded = !expanded;
    try {
      localStorage.setItem(RAIL_KEY, expanded ? "1" : "0");
    } catch {
      // not persisted: fine
    }
  }

  // The width the rail's scrollbar takes (0: none, or an overlay one). The rail is widened by as
  // much, so that the scrollbar never covers or squeezes the tabs.
  let railOuter = $state(0);
  let railInner = $state(0);
  const railBar = $derived(Math.max(0, railOuter - railInner - 1)); // 1: its border

  // Full screen (Android, desktop, iPad). On an iPhone the button says how to add the app to the
  // home screen instead; hidden in an installed app (lib/fullscreen.ts).
  let fullscreen = $state(false);
  const fullscreenMode = browserFullscreenMode();

  async function toggleFullscreen() {
    if (fullscreenMode === "install") {
      app.toast(t("app.fullscreen_ios"), "info", 12000);
      return;
    }
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen({ navigationUI: "hide" });
    } catch {
      app.toast(t("app.fullscreen_unavailable"), "error");
    }
  }

  // On a phone the expanded rail covers the page: fold it once something is picked.
  function foldOnPhone() {
    if (expanded && window.matchMedia("(max-width: 699px)").matches) toggleRail();
  }

  function select(tab: Tab) {
    if (isMenu(tab)) {
      nav.toggleMenu(tab); // the view only changes once a sub-tab is picked
      return;
    }
    nav.select(tab);
    foldOnPhone();
  }

  /** The sub-tabs of a menu, shown under it in the rail while it is unfolded. */
  const SUBS: Record<Menu, readonly (readonly [Param | Tool, TextKey])[]> = {
    params: PARAMS,
    more: TOOLS,
  };
  /** The sub-tab shown, if any: the unfolded menu may not be the current tab's. */
  const currentSub = $derived(
    nav.tab === "params" ? nav.param : nav.tab === "more" ? nav.tool : null,
  );

  function selectSub(menu: Menu, key: Param | Tool) {
    if (menu === "params") nav.selectParam(key as Param);
    else nav.selectTool(key as Tool);
    foldOnPhone();
  }

  // The views that also work while the server has no DSP.
  const worksWithoutDsp = $derived(
    nav.tab === "settings" || nav.tab === "help" || (nav.tab === "more" && nav.tool === "limiter"),
  );

  // Keeps the sub-tabs, then the one selected, in sight in the rail (it scrolls on a short screen).
  function reveal(node: HTMLElement) {
    node.scrollIntoView({ block: "nearest" });
    $effect(() => {
      node.querySelector(`[data-sub="${currentSub}"]`)?.scrollIntoView({ block: "nearest" });
    });
  }

  onMount(() => {
    void app.start();
    // Any interaction counts as activity for Control (throttled in app.activity).
    const onActivity = () => app.activity();
    const onPop = () => nav.fromHash();
    const onFullscreen = () => (fullscreen = document.fullscreenElement !== null);
    document.addEventListener("fullscreenchange", onFullscreen);
    window.addEventListener("popstate", onPop);
    window.addEventListener("pointerdown", onActivity, { passive: true });
    window.addEventListener("keydown", onActivity);
    return () => {
      window.removeEventListener("pointerdown", onActivity);
      window.removeEventListener("keydown", onActivity);
      window.removeEventListener("popstate", onPop);
      document.removeEventListener("fullscreenchange", onFullscreen);
    };
  });
</script>

{#if app.view === "shutdown"}
  <ShutdownScreen />
{:else if app.view === "login"}
  <Login />
{:else if app.view === "app"}
  <div class="layout" class:expanded style:--bar="{railBar}px">
    <nav
      aria-label={t("app.views")}
      bind:offsetWidth={railOuter}
      bind:clientWidth={railInner}
    >
      <button
        class="fold"
        onclick={toggleRail}
        aria-expanded={expanded}
        aria-label={expanded ? t("app.rail_collapse") : t("app.rail_expand")}
        title={expanded ? t("app.collapse") : t("app.expand")}
      >
        <span class="icon" aria-hidden="true">{expanded ? "«" : "»"}</span>
      </button>
      <RailStatus {expanded} onpick={foldOnPhone} />
      {#each TABS as [key, textKey, icon] (key)}
        {@const text = t(textKey)}
        <button
          class:selected={nav.tab === key}
          onclick={() => select(key)}
          aria-current={nav.tab === key}
          aria-expanded={isMenu(key) ? nav.menu === key : undefined}
          disabled={app.screenLocked && nav.tab !== key}
          title={text}
        >
          <span class="icon" aria-hidden="true">{icon}</span>
          <span class="text">{text}</span>
        </button>
        {#if isMenu(key) && nav.menu === key}
          <div class="subs" role="group" aria-label={text} {@attach reveal}>
            {#each SUBS[key] as [sub, subKey] (sub)}
              <button
                data-sub={sub}
                class:selected={currentSub === sub}
                onclick={() => selectSub(key, sub)}
                aria-current={currentSub === sub}
                disabled={app.screenLocked && currentSub !== sub}
                title={t(subKey)}><SubTabIcon name={sub} /><span>{t(subKey)}</span></button
              >
            {/each}
          </div>
        {/if}
      {/each}
      <RailLock {expanded} onpick={foldOnPhone} />
      {#if fullscreenMode !== "none"}
        <button
          class="bottom"
          onclick={toggleFullscreen}
          aria-pressed={fullscreenMode === "api" ? fullscreen : undefined}
          title={fullscreen ? t("app.fullscreen_exit") : t("app.fullscreen")}
        >
          <span class="icon" aria-hidden="true">{fullscreen ? "🗗" : "⛶"}</span>
          <span class="text">{fullscreen ? t("app.fullscreen_exit") : t("app.fullscreen")}</span>
        </button>
      {/if}
      {#if !app.viewOnly && !app.noDsp}<MuteAllButton {expanded} />{/if}
    </nav>
    {#if expanded}
      <button class="scrim" aria-label={t("app.rail_collapse")} onclick={toggleRail}></button>
    {/if}
    <div class="page">
      <div class="banners">
        {#if app.device || app.noDsp}<ConnectionBanner />{/if}
        <MuteAllBanner />
      </div>
      <main>
        {#if app.noDsp && !worksWithoutDsp}
          <NoDsp />
        {:else if !app.device && !app.noDsp}
          <p class="muted center">
            {#if !app.connected}
              {app.deviceId ? t("app.connecting_dsp", { dsp: app.deviceId }) : t("app.connecting")}
            {:else if app.status?.status === "offline"}
              {app.status.error
                ? t("app.dsp_unreachable_error", { error: app.status.error })
                : t("app.dsp_unreachable")}
            {:else}
              {t("app.waiting_dsp")}
            {/if}
          </p>
        {:else if nav.tab === "live"}
          <LiveView />
        {:else if nav.tab === "params"}
          <ParamView />
        {:else if nav.tab === "channels"}
          <ChannelsView />
        {:else if nav.tab === "aio"}
          <AllInOne />
        {:else if nav.tab === "more"}
          {#if nav.tool === "loud"}<TooLoud />{:else}<LimiterCalc />{/if}
        {:else if nav.tab === "presets"}
          <Presets />
        {:else if nav.tab === "help"}
          <Help />
        {:else}
          <Settings />
        {/if}
      </main>
    </div>
  </div>
  <Toasts />
{/if}

<style>
  .layout {
    --rail: 56px;
    --rail-open: 210px;
    position: relative;
    height: 100%;
    display: grid;
    grid-template-columns: calc(var(--rail) + var(--bar)) 1fr;
    /* Installed app with a translucent status bar, notches in landscape */
    padding-top: env(safe-area-inset-top);
    padding-left: env(safe-area-inset-left);
    padding-right: env(safe-area-inset-right);
    box-sizing: border-box;
  }
  nav {
    position: relative;
    z-index: 5;
    width: calc(var(--rail) + var(--bar));
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 6px 0 env(safe-area-inset-bottom);
    background: var(--panel);
    border-right: 1px solid var(--line);
    overflow: hidden auto;
    transition: width 0.15s ease;
  }
  nav button {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 52px;
    margin: 0 6px;
    padding: 0 10px;
    border: none;
    border-radius: 8px;
    background: none;
    color: var(--muted);
    white-space: nowrap;
    text-align: left;
  }
  nav .icon {
    flex: 0 0 24px;
    font-size: 1.25rem;
    text-align: center;
  }
  nav .text {
    font-size: 0.95rem;
    opacity: 0;
    transition: opacity 0.1s;
  }
  nav button.selected {
    color: var(--accent);
    background: var(--panel-2);
  }
  /* Sub-tabs (Params, …): their names also show in the folded rail, under the
     icon, on two lines if needed. */
  .subs {
    display: grid;
    gap: 2px;
    margin: 0 2px 6px;
  }
  .subs button {
    display: grid;
    align-content: center;
    justify-items: center;
    gap: 1px;
    min-height: 44px;
    min-width: 0;
    margin: 0;
    padding: 2px 1px;
    overflow: hidden;
    font-size: 0.72rem;
    line-height: 1.15;
    text-align: center;
    white-space: normal;
  }
  .expanded .subs {
    margin: 0 6px 6px 22px;
    padding-left: 8px;
    border-left: 1px solid var(--line);
  }
  .expanded .subs button {
    display: flex;
    gap: 10px;
    min-height: 40px;
    padding: 0 10px;
    font-size: 0.9rem;
    text-align: left;
    white-space: nowrap;
  }
  /* Russian names are longer: smaller, to be read whole in the folded rail. */
  :global(html[lang="ru"]) .layout:not(.expanded) .subs button {
    font-size: 0.55rem;
    letter-spacing: -0.04em;
  }
  /* Mouse: tighter, so that the sub-tabs fit with the tabs on a usual screen. */
  @media (hover: hover) and (pointer: fine) {
    nav > button {
      min-height: 44px;
    }
    .subs button {
      min-height: 36px;
    }
    .expanded .subs button {
      min-height: 32px;
    }
  }
  nav .fold {
    min-height: 44px;
    margin-bottom: 6px;
  }

  .expanded nav {
    width: calc(var(--rail-open) + var(--bar));
  }
  .expanded nav .text {
    opacity: 1;
  }
  .scrim {
    display: none;
  }
  .page {
    grid-column: 2; /* stays put when the expanded rail floats (phone) */
    min-width: 0;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    min-height: 0;
  }
  main {
    grid-row: 2;
    overflow: auto;
    padding: 12px;
    min-height: 0;
  }
  .center {
    text-align: center;
    margin-top: calc(20vh / var(--zoom));
  }
  /* Phone: the expanded rail floats over the page instead of squeezing it. */
  @media (max-width: 699px) {
    .expanded nav {
      position: absolute;
      top: 0;
      bottom: 0;
      left: 0;
      box-shadow: 4px 0 16px #0008;
    }
    .expanded .scrim {
      display: block;
      position: absolute;
      inset: 0;
      z-index: 4;
      min-height: 0;
      border: none;
      border-radius: 0;
      background: #0006;
    }
  }
  /* Wider screens: the expanded rail pushes the page. */
  @media (min-width: 700px) {
    .expanded {
      grid-template-columns: calc(var(--rail-open) + var(--bar)) 1fr;
    }
  }
</style>
