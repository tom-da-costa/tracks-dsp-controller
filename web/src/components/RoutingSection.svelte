<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Which inputs feed one output (its row of the routing matrix).
  import type { OutputChannel } from "../lib/types";
  import RoutingRow from "./RoutingRow.svelte";
  import Section from "./Section.svelte";

  interface Props {
    channel: OutputChannel;
    path: string;
    id?: string;
    title?: string;
  }

  let { channel, path, id = "routing", title }: Props = $props();
</script>

<Section {id} title={title ?? t("routing.title")} kind="matrix">
  <RoutingRow {channel} {path} />
</Section>
