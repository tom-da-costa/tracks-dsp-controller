<script lang="ts">
  // In place of the views that need a DSP, while the server has none (started without --dsp, or
  // the last one was removed): the form to add one. Every client gets the DSP added.
  import { app } from "../lib/app.svelte";
  import { t } from "../lib/i18n/index.svelte";
  import AddDsp from "./AddDsp.svelte";
</script>

<section class="card">
  <h2>{t("dsp.none")}</h2>
  {#if app.viewOnly}
    <p class="muted">{t("dsp.none_read_only")}</p>
  {:else}
    <p class="muted">{t("dsp.none_hint")}</p>
    <AddDsp standalone />
  {/if}
</section>

<style>
  section {
    max-width: 440px;
    margin: 0 auto;
  }
  p {
    margin: 0;
  }
</style>
