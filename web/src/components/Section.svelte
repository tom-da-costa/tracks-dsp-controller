<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // A collapsible card of the channel detail, with the "not hardware-verified" badge. In a
  // strip (lib/layout.ts) only the badge, the actions and the content are shown.
  import type { Snippet } from "svelte";
  import { app } from "../lib/app.svelte";
  import { inDesk, inStrip } from "../lib/layout";
  import { nav } from "../lib/nav.svelte";

  interface Props {
    id: string;
    title: string;
    /** Parameter kind (registry name) used for the verification badge. */
    kind?: string;
    /** Unfolded until the user folds it (default), or the reverse. */
    startOpen?: boolean;
    /** Always unfolded: a plain title. */
    fixed?: boolean;
    actions?: Snippet;
    children: Snippet;
  }

  let { id, title, kind, startOpen = true, fixed = false, actions, children }: Props = $props();

  const bare = inStrip();
  const desk = inDesk();
  const plain = $derived(fixed || desk);
  const open = $derived(plain || nav.isOpen(id, startOpen));
  const unverified = $derived(kind !== undefined && !app.verified(kind));
  const blocked = $derived(unverified && !app.hello?.experimental);
</script>

{#snippet badge()}
  {#if unverified}
    <span
      class="badge"
      class:blocked
      title={blocked ? t("section.blocked_title") : t("section.unverified_title")}
      >{blocked ? t("section.blocked") : t("section.unverified")}</span
    >
  {/if}
{/snippet}

{#if bare}
  <div class="bare">
    {#if unverified || actions}
      <div class="bare-head">{@render badge()}{#if actions}{@render actions()}{/if}</div>
    {/if}
    {@render children()}
  </div>
{:else}
<section class="card" class:desk id={`section-${id}`}>
  <header>
    {#if plain}
      <h3 class="title">{title}</h3>
    {:else}
      <button class="title" onclick={() => nav.toggle(id, startOpen)} aria-expanded={open}>
        <span class="chevron" class:open aria-hidden="true">›</span>{title}
      </button>
    {/if}
    {@render badge()}
    {#if actions && open}<div class="actions">{@render actions()}</div>{/if}
  </header>
  {#if open}<div class="body">{@render children()}</div>{/if}
</section>
{/if}

<style>
  section {
    padding: 4px 12px;
    break-inside: avoid;
    margin-bottom: 10px;
  }
  /* As tall as its place in the page, its content too. */
  .desk {
    display: flex;
    flex-direction: column;
    min-height: 0;
    margin: 0;
  }
  .desk header {
    min-height: 42px;
  }
  .desk .body {
    container: card / inline-size;
    flex: 1;
    min-height: 0;
  }
  header {
    display: flex;
    flex-wrap: wrap; /* only when the title's longest word and the actions do not fit */
    align-items: center;
    gap: 8px;
    min-height: 48px;
  }
  .title {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    border: none;
    background: none;
    padding: 0;
    font-weight: 600;
    font-size: 1rem;
    text-align: left;
  }
  .chevron {
    display: inline-block;
    width: 12px;
    color: var(--muted);
    transition: transform 0.15s;
  }
  .chevron.open {
    transform: rotate(90deg);
  }
  .badge {
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid var(--warn);
    color: var(--warn);
    white-space: nowrap;
  }
  .badge.blocked {
    border-color: var(--danger);
    color: var(--danger);
  }
  .actions {
    margin-left: auto;
    display: flex;
    gap: 6px;
  }
  .body {
    padding-bottom: 10px;
  }
  .bare {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .bare-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 6px;
  }
</style>
