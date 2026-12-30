<script lang="ts">
  // Icon of a sub-tab of the rail (Params, …), in the text's colour. Drawn for this app: a setting
  // that has a curve shows its shape (level in → level out for the dynamics).
  import type { Param, Tool } from "../lib/nav.svelte";

  const PATHS: Record<Param | Tool, string> = {
    // two links of a chain
    link: "M10 8H7a4 4 0 0 0 0 8h3M14 8h3a4 4 0 0 1 0 8h-3M9 12h6",
    // two cables that cross
    matrix: "M3 6h3c6 0 6 12 12 12h3M3 18h3c6 0 6-12 12-12h3",
    // a fader
    gain: "M12 3v5M12 14v7M7 8h10v6H7z",
    // a clock
    delay: "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18zM12 7v5l3 3",
    // a bell
    eq: "M2 17h3c5 0 4-11 7-11s2 11 7 11h3",
    // a band between a high-pass and a low-pass
    filters: "M2 19c5 0 3-12 8-12h4c5 0 3 12 8 12",
    // a softer slope above the knee
    comp: "M3 3v18h18M6 18l6-8 8-3",
    // a ceiling
    limit: "M3 3v18h18M6 18l6-10h8",
    // nothing below the threshold
    gate: "M3 3v18h18M6 17.5h6V11l7-7",
    // sliders side by side
    geq: "M5 4v16M12 4v16M19 4v16M3 9h4M10 15h4M17 7h4",
    // a warning beacon
    loud: "M7 17v-4a5 5 0 0 1 10 0v4M4 17h16v4H4zM12 2v2M4 5l1.5 1.5M20 5l-1.5 1.5",
    // levels, each with its peak above
    peaks: "M6 20v-6M12 20v-9M18 20v-4M4 10h4M10 5h4M16 12h4",
    // a calculator
    limiter: "M6 3h12v18H6zM9 7h6M9 12v.01M12 12v.01M15 12v.01M9 16v.01M12 16v.01M15 16v.01",
  };

  let { name }: { name: Param | Tool } = $props();
</script>

<svg viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>

<style>
  svg {
    flex: none;
    width: 18px;
    height: 18px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
