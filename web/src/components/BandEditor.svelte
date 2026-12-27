<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // The settings of one PEQ band: type, frequency, gain, Q. A field may still send its last
  // value just after another band is picked: give each band its own editor (a keyed block), so
  // that the value goes to the band it was set on.
  import { app } from "../lib/app.svelte";
  import { usesGain } from "../lib/response";
  import { formatDb, formatHz, formatQ, logIndexStep } from "../lib/scale";
  import type { PeqBand } from "../lib/types";
  import Field from "./Field.svelte";

  interface Props {
    band: PeqBand;
    /** The band's index. */
    n: number;
    path: string;
  }

  let { band, n, path }: Props = $props();

  const profile = $derived(app.hello?.profile);
  const limits = $derived(app.hello?.limits);
  const editable = $derived(app.editable("peq"));
  const types = $derived(profile?.peq_types ?? []);

  function setBand(change: Partial<PeqBand>) {
    void app.set(`${path}.peq.${n}`, change);
  }
</script>

{#if profile && limits}
  <label class="choice">
    <span>{t("peq.type")}</span>
    <select
      value={band.type}
      disabled={!editable}
      onchange={(e) => setBand({ type: Number((e.currentTarget as HTMLSelectElement).value) })}
    >
      {#each types as name, i (i)}<option value={i}>{name}</option>{/each}
    </select>
  </label>
  <Field
    label={t("field.frequency")}
    value={band.freq_hz}
    min={profile.freq_min_hz}
    max={profile.freq_max_hz}
    unit="Hz"
    scale="log"
    next={(v, d) =>
      logIndexStep(v, profile.freq_min_hz, profile.freq_max_hz, profile.freq_steps ?? 300, d)}
    format={formatHz}
    disabled={!editable}
    onchange={(v) => setBand({ freq_hz: v })}
  />
  <Field
    label={t("param.gain")}
    value={band.gain_db}
    min={limits.eq_gain_db[0]}
    max={limits.eq_gain_db[1]}
    unit="dB"
    step={0.1}
    resolution={0.1}
    origin={0}
    format={(v) => formatDb(v)}
    disabled={!editable || !usesGain(types[band.type] ?? "Peak")}
    onchange={(v) => setBand({ gain_db: v })}
  />
  <Field
    label="Q"
    value={band.q}
    min={profile.q_min}
    max={profile.q_max}
    scale="log"
    next={(v, d) => logIndexStep(v, profile.q_min, profile.q_max, profile.q_steps ?? 100, d)}
    format={formatQ}
    disabled={!editable}
    onchange={(v) => setBand({ q: v })}
  />
{/if}

<style>
  .choice {
    display: grid;
    grid-template-columns: minmax(80px, 120px) 1fr;
    align-items: center;
    align-self: start;
    gap: 6px;
    padding: 6px 0;
    color: var(--muted);
    font-size: 0.9rem;
  }
  .choice select {
    min-height: 36px;
    color: var(--text);
  }
</style>
