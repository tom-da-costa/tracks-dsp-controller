<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // "DJ light" tab: one indicator that fills the screen, for whoever sets the volume. It lights
  // in the compressor's colour when at least one output's compressor or limiter acts or a channel
  // clips (a single colour, so that it does not flash between several) and says TOO LOUD;
  // otherwise it stays grey and says VOLUME OK. The channels concerned are listed with their
  // names (lib/loud.ts). How bright it lights is set at the bottom (from nearly grey to the full
  // colour), remembered in this browser. Under it, how many times each channel clipped since the
  // last reset (lib/counters.ts), which leads to the Peaks tab.
  import { app } from "../lib/app.svelte";
  import { clippedChannels, loudness } from "../lib/loud";
  import { nav, slotLabel } from "../lib/nav.svelte";
  import { COMP_COLOR } from "../lib/scale";

  /** "Out 3 (Sub), Out 4 (Kick)" for a list of channel paths. */
  function names(paths: string[]): string {
    return paths
      .map((path) => {
        const [side, n] = path.split(".");
        const channels = side === "inputs" ? app.device?.inputs : app.device?.outputs;
        const name = channels?.[Number(n)]?.name;
        return `${slotLabel(path)}${name ? ` (${name})` : ""}`;
      })
      .join(", ");
  }

  const STORAGE_KEY = "dsp408.loud.brightness";
  const MIN_BRIGHTNESS = 20;

  function loadBrightness(): number {
    try {
      const saved = Number(localStorage.getItem(STORAGE_KEY));
      if (saved >= MIN_BRIGHTNESS && saved <= 100) return saved;
    } catch {
      // storage unavailable: the default
    }
    return MIN_BRIGHTNESS; // dim by default: it lights often, it should not dazzle
  }

  let brightness = $state(loadBrightness());

  function saveBrightness() {
    try {
      localStorage.setItem(STORAGE_KEY, String(brightness));
    } catch {
      // not persisted: fine
    }
  }

  /** The lit colour, mixed with the grey of the unlit panel below full brightness. */
  const litColor = $derived(`color-mix(in srgb, ${COMP_COLOR} ${brightness}%, var(--panel))`);

  const loud = $derived(loudness(app.meters, app.device?.inputs.length ?? 0));
  const live = $derived(loud !== null);
  const lit = $derived(loud?.lit ?? false);
  // One line for the compressors, one for the limiters, one for the clipping channels.
  const compLine = $derived(
    loud?.compressing.length
      ? t("loud.compressor", { names: names(loud.compressing) })
      : t("loud.no_compressor"),
  );
  const limitLine = $derived(
    loud?.limiting.length ? t("loud.limiter", { names: names(loud.limiting) }) : t("loud.no_limiter"),
  );
  const clipLine = $derived(
    loud?.clipping.length ? t("loud.clip", { names: names(loud.clipping) }) : t("loud.no_clip"),
  );
  const clipped = $derived(
    clippedChannels(app.counters)
      .map(({ path, clips }) => `${names([path])} × ${clips}`)
      .join(", "),
  );
</script>

<div class="loud">
  <div
    class="light"
    class:lit
    class:dim={brightness < 60}
    style:--c={litColor}
    style:--glow={`${Math.round((40 * brightness) / 100)}px`}
    role="status"
    aria-live="polite"
    aria-label={!live
      ? t("loud.no_data")
      : lit
        ? t("loud.aria_lit", { comp: compLine, limit: limitLine, clip: clipLine })
        : t("loud.ok")}
  >
    <!-- Both texts keep their place, so that nothing moves when it flashes. -->
    <strong>
      <span class:shown={live && lit}>{t("loud.title")}</span>
      <span class:shown={live && !lit}>{t("loud.ok")}</span>
      <span class:shown={!live}>–</span>
    </strong>
    {#if live}
      <span class="detail">{compLine}</span>
      <span class="detail">{limitLine}</span>
      <span class="detail">{clipLine}</span>
    {:else}
      <span class="detail">{t("loud.no_data_long")}</span>
    {/if}
  </div>
  <p class="hint">{t("loud.hint")}</p>
  <button class="clipped" onclick={() => nav.selectTool("peaks")} disabled={app.screenLocked}
    >{clipped ? t("loud.clipped", { names: clipped }) : t("loud.no_clipped")}</button
  >
  <label class="brightness">
    <span>{t("loud.brightness")}</span>
    <input
      type="range"
      min={MIN_BRIGHTNESS}
      max="100"
      step="5"
      bind:value={brightness}
      onchange={saveBrightness}
      disabled={app.screenLocked}
    />
    <span class="value">{brightness} %</span>
  </label>
</div>

<style>
  .loud {
    zoom: calc(1 / var(--zoom)); /* read from a distance: always at full size */
    height: 100%;
    min-height: 280px;
    display: grid;
    grid-template-rows: 1fr auto auto auto;
    gap: 12px;
  }
  .light {
    display: grid;
    place-content: center;
    justify-items: center;
    gap: 8px;
    padding: 16px;
    border-radius: var(--radius);
    border: 2px solid var(--line);
    background: var(--panel);
    color: var(--muted);
    text-align: center;
  }
  .light.lit {
    background: var(--c);
    border-color: var(--c);
    color: #000;
    box-shadow: 0 0 var(--glow) var(--c);
  }
  .light.lit.dim {
    color: #fff; /* black would not read on a dim colour */
  }
  strong {
    display: grid;
    align-items: center;
    font-size: clamp(3rem, 12vw, 12rem);
    font-weight: 900;
    line-height: 1;
    letter-spacing: 0.02em;
  }
  strong span {
    grid-area: 1 / 1;
    visibility: hidden;
  }
  strong .shown {
    visibility: visible;
  }
  /* A longer word in Russian: it must fit a narrow phone. */
  :global(html[lang="ru"]) strong {
    font-size: clamp(2rem, 11vw, 12rem);
  }
  .detail {
    font-size: clamp(1rem, 3vw, 1.6rem);
    font-weight: 700;
  }
  .brightness {
    display: grid;
    grid-template-columns: auto minmax(0, 320px) 6ch;
    justify-content: center;
    align-items: center;
    gap: 10px;
    color: var(--muted);
    font-size: 0.9rem;
  }
  .brightness input {
    width: 100%;
    min-height: var(--tap);
  }
  .brightness .value {
    font-variant-numeric: tabular-nums;
    text-align: right;
    white-space: nowrap;
  }
  .clipped {
    justify-self: center;
    max-width: 100%;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .hint {
    margin: 0;
    text-align: center;
    font-size: clamp(1rem, 2.6vw, 1.4rem);
    color: var(--text);
  }
</style>
