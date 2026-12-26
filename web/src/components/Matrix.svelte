<script lang="ts">
  import { t } from "../lib/i18n/index.svelte";
  // Params > Routing: the same routing twice, as a grid (RoutingGrid.svelte) then as cables
  // (a patch bay, here), to use the one that suits, or show only that one (lib/routingview).
  // The patch bay: inputs on the left, outputs on the right, a cable for each input sent to an
  // output, and a small box with its name inside that output. To connect: drag from a channel
  // to one on the other side, or tap both. To disconnect: tap the cable (or both its ends), then
  // its ✕ (two steps: it cuts the sound), or right- or middle-click it.
  import { MediaQuery } from "svelte/reactivity";
  import { app } from "../lib/app.svelte";
  import { slotLabel } from "../lib/nav.svelte";
  import { boxAt, cable, inputPort, layout, outputPort, type Point } from "../lib/patchbay";
  import type { Channel } from "../lib/types";
  import { pointIn } from "../lib/zoom";
  import { routingView } from "../lib/routingview.svelte";
  import ChipBar from "./ChipBar.svelte";
  import RoutingGrid from "./RoutingGrid.svelte";

  type Side = "inputs" | "outputs";
  interface End {
    side: Side;
    index: number;
  }

  const DRAG_PX = 6; // less than that is a tap
  const REACH_PX = 24; // how far beside a channel a cable can be dropped
  const NARROW_PX = 420; // below that, an output's name does not fit beside its number
  const WIDE_PX = 560; // from there, the grid shows the inputs' names on both sides

  const device = $derived(app.device);
  const both = $derived(routingView.view === "both");
  const editable = $derived(app.editable("matrix"));
  const short = new MediaQuery("max-height: 499px");
  let width = $state(600);
  const narrow = $derived(width < NARROW_PX && !short.current);
  const bay = $derived(
    layout(
      device?.inputs.length ?? 0,
      device?.outputs.length ?? 0,
      width,
      short.current ? 30 : narrow ? 76 : 62,
      short.current ? 5 : narrow ? 8 : 12,
    ),
  );

  // Routings sent and not yet confirmed, per output: a second change of the same output starts
  // from them, not from the DSP's older mask.
  let wanted = $state<Record<number, boolean[]>>({});
  const matrix = $derived((device?.outputs ?? []).map((output, o) => wanted[o] ?? output.matrix));

  async function route(input: number, output: number, on: boolean) {
    const current = matrix[output];
    if (!editable || !current || current[input] === on) return;
    const next = current.map((was, i) => (i === input ? on : was));
    wanted[output] = next;
    const sent = wanted[output];
    await app.set(`outputs.${output}.matrix`, next);
    if (wanted[output] === sent) delete wanted[output];
  }

  /** The cable tapped, and the channel tapped (waiting for the other end). */
  let picked = $state<{ input: number; output: number } | null>(null);
  let armed = $state<End | null>(null);
  let drag = $state<{ from: End; at: Point; moved: boolean } | null>(null);
  let start: Point = { x: 0, y: 0 };
  let dragged = false; // the click that ends a drag is not a tap
  let view = $state<HTMLDivElement>();

  const cables = $derived(
    matrix.flatMap((row, output) =>
      row.flatMap((on, input) => {
        const [a, b] = [bay.inputs[input], bay.outputs[output]];
        if (!on || !a || !b) return [];
        const [from, to] = [inputPort(a), outputPort(b)];
        const isPicked = picked?.input === input && picked.output === output;
        // Around the channel held or tapped, or the cable tapped, the others fade.
        const end = drag?.moved ? drag.from : armed;
        const faded = picked
          ? !isPicked
          : end !== null && end.index !== (end.side === "inputs" ? input : output);
        const mid = { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 };
        return [{ key: `${input}-${output}`, input, output, d: cable(from, to), isPicked, faded, mid }];
      }),
    ),
  );
  const pickedCable = $derived(cables.find((c) => c.isPicked));

  const other = (side: Side): Side => (side === "inputs" ? "outputs" : "inputs");
  const target = $derived(
    drag?.moved ? boxAt(drag.at, bay[other(drag.from.side)], REACH_PX) : null,
  );
  /** The cable in hand: from the channel dragged to the pointer, or to the channel under it. */
  const loose = $derived.by(() => {
    if (!drag?.moved) return null;
    const { from, at } = drag;
    const mine = bay[from.side][from.index];
    if (!mine) return null;
    const theirs = target === null ? undefined : bay[other(from.side)][target];
    const input = from.side === "inputs" ? from.index : target;
    return {
      d:
        from.side === "inputs"
          ? cable(inputPort(mine), theirs ? outputPort(theirs) : at)
          : cable(theirs ? inputPort(theirs) : at, outputPort(mine)),
      color: input === null ? "var(--text)" : app.color(`inputs.${input}`),
    };
  });

  const pair = (a: End, b: End) =>
    a.side === "inputs" ? ([a.index, b.index] as const) : ([b.index, a.index] as const);

  function point(event: PointerEvent): Point {
    return pointIn(event, view!.getBoundingClientRect(), width);
  }

  function down(event: PointerEvent, from: End) {
    dragged = false;
    if (!editable || event.button !== 0 || !event.isPrimary) return;
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    start = point(event);
    drag = { from, at: start, moved: false };
  }

  function move(event: PointerEvent) {
    if (!drag) return;
    drag.at = point(event);
    if (!drag.moved && Math.hypot(drag.at.x - start.x, drag.at.y - start.y) >= DRAG_PX) {
      drag.moved = true;
      dragged = true;
      clear();
    }
  }

  function up() {
    if (drag?.moved && target !== null) {
      const [input, output] = pair(drag.from, { side: other(drag.from.side), index: target });
      void route(input, output, true);
    }
    drag = null;
    // The click that ends the drag comes right after this event, or never.
    setTimeout(() => (dragged = false));
  }

  function tap(end: End) {
    if (dragged || !editable) return;
    picked = null;
    if (!armed || armed.side === end.side) {
      armed = armed?.side === end.side && armed.index === end.index ? null : end;
      return;
    }
    const [input, output] = pair(armed, end);
    armed = null;
    // Already connected: offer to disconnect, as a tap on the cable does.
    if (matrix[output]?.[input]) picked = { input, output };
    else void route(input, output, true);
  }

  function pick(input: number, output: number) {
    if (!editable) return;
    armed = null;
    picked = picked?.input === input && picked.output === output ? null : { input, output };
  }

  function unplug() {
    if (picked) void route(picked.input, picked.output, false);
    picked = null;
  }

  /** Middle or right button of a mouse (a long press on a touch screen does not count). */
  function auxClick(event: MouseEvent, input: number, output: number) {
    if (event.button !== 1 && event.button !== 2) return;
    event.preventDefault();
    clear();
    void route(input, output, false);
  }

  function clear() {
    picked = null;
    armed = null;
  }

  function key(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    clear();
    drag = null;
  }

  const nameOf = (side: Side, index: number) => device?.[side][index]?.name || slotLabel(`${side}.${index}`);
  const cell = (input: number, output: number) =>
    t("matrix.cell", { input: nameOf("inputs", input), output: nameOf("outputs", output) });
  const isUsed = (side: Side, index: number) =>
    side === "outputs" ? !!matrix[index]?.some(Boolean) : matrix.some((row) => row[index]);
</script>

<svelte:window onkeydown={key} />

{#snippet column(side: Side, channels: Channel[])}
  {#each channels as channel, index (index)}
    {@const box = bay[side][index]}
    {#if box}
      <button
        class="end {side}"
        class:armed={(armed?.side === side && armed.index === index) ||
          (drag?.moved && drag.from.side === side && drag.from.index === index)}
        class:wanted={(armed !== null && armed.side !== side) ||
          (drag?.moved && drag.from.side !== side)}
        class:target={drag?.moved && drag.from.side !== side && target === index}
        class:used={isUsed(side, index)}
        style:--ch={app.color(`${side}.${index}`)}
        style:left={`${box.x}px`}
        style:top={`${box.y}px`}
        style:width={`${box.w}px`}
        style:height={`${box.h}px`}
        aria-pressed={armed?.side === side && armed.index === index}
        disabled={!editable}
        onpointerdown={(e) => down(e, { side, index })}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={() => (drag = null)}
        onclick={() => tap({ side, index })}
      >
        <span class="slot">{slotLabel(`${side}.${index}`)}</span>
        <strong>{channel.name || "—"}</strong>
        {#if side === "outputs"}
          {@const sources = (matrix[index] ?? []).flatMap((on, input) => (on ? [input] : []))}
          <span class="sources" class:many={sources.length > 2}>
            {#each sources as input (input)}
              <!-- Short screen, one line per output: no room for more than two names. -->
              <span class="source" style:--in={app.color(`inputs.${input}`)} title={cell(input, index)}
                >{short.current && sources.length > 2
                  ? slotLabel(`inputs.${input}`).replace("In ", "")
                  : nameOf("inputs", input)}</span
              >
            {/each}
          </span>
        {/if}
        <span class="port" aria-hidden="true"></span>
      </button>
    {/if}
  {/each}
{/snippet}

{#if device}
  <div class="matrix" bind:clientWidth={width}>
    <header>
      <h2>{t("routing.title")}</h2>
      <ChipBar
        items={[
          { key: "both", label: t("matrix.show_both") },
          { key: "grid", label: t("matrix.grid") },
          { key: "cables", label: t("matrix.show_cables") },
        ]}
        selected={routingView.view}
        onselect={(view) => {
          clear();
          routingView.set(view);
        }}
        label={t("matrix.show")}
      />
    </header>
    {#if both}<p class="same">⇅ {t("matrix.same")}</p>{/if}
    {#if routingView.grid}
      {#if both}<h3>{t("matrix.grid")}</h3>{/if}
      <p class="hint muted">
        {#if both}{t("matrix.grid_same")}{/if}
        {t("matrix.grid_hint")}
      </p>
      <RoutingGrid
        {device}
        {matrix}
        {editable}
        wide={width >= WIDE_PX}
        label={cell}
        onroute={(input, output, on) => {
          clear();
          void route(input, output, on);
        }}
      />
    {/if}
    {#if routingView.cables}
      {#if both}<h3 class="cables">{t("matrix.cables")}</h3>{/if}
      <p class="hint muted">{t("matrix.hint")}</p>
      <!-- The right and middle buttons disconnect a cable: no menu, no autoscroll here. -->
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="bay"
        class:narrow
        bind:this={view}
        style:height={`${bay.height}px`}
        oncontextmenu={(e) => e.preventDefault()}
        onmousedown={(e) => e.button === 1 && e.preventDefault()}
      >
        <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
        <svg {width} height={bay.height} onclick={clear}>
          {#each cables as c (c.key)}
            <path class="cable" class:faded={c.faded} class:picked={c.isPicked} d={c.d} stroke={app.color(`inputs.${c.input}`)} />
          {/each}
          <!-- Above every cable, wider than them: easy to tap. -->
          {#each cables as c (c.key)}
            <path
              class="hit"
              class:locked={!editable}
              d={c.d}
              role="button"
              tabindex={editable ? 0 : -1}
              aria-label={cell(c.input, c.output)}
              aria-pressed={c.isPicked}
              onclick={(e) => {
                e.stopPropagation();
                pick(c.input, c.output);
              }}
              onauxclick={(e) => auxClick(e, c.input, c.output)}
              onkeydown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  pick(c.input, c.output);
                } else if ((e.key === "Delete" || e.key === "Backspace") && c.isPicked) {
                  unplug();
                }
              }}><title>{cell(c.input, c.output)}</title></path
            >
          {/each}
          {#if loose}<path class="cable loose" class:plugged={target !== null} d={loose.d} stroke={loose.color} />{/if}
        </svg>
        {@render column("inputs", device.inputs)}
        {@render column("outputs", device.outputs)}
        {#if pickedCable && editable}
          <button
            class="unplug"
            style:left={`${pickedCable.mid.x}px`}
            style:top={`${pickedCable.mid.y}px`}
            title={t("matrix.disconnect", { cell: cell(pickedCable.input, pickedCable.output) })}
            aria-label={t("matrix.disconnect", { cell: cell(pickedCable.input, pickedCable.output) })}
            onclick={unplug}>✕</button
          >
        {/if}
      </div>
    {/if}
  </div>
{/if}

<style>
  .matrix {
    max-width: 960px;
    margin: 0 auto;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 16px;
    margin-bottom: 8px;
  }
  header :global(.chips) {
    padding: 0;
  }
  h2,
  h3 {
    margin: 0;
  }
  h3 {
    font-size: 1.05rem;
  }
  .same {
    margin: 8px 0 16px;
    padding: 8px 12px;
    border-left: 3px solid var(--info);
    border-radius: 6px;
    background: var(--panel);
    font-size: 0.9rem;
  }
  .cables {
    margin-top: 28px;
    padding-top: 20px;
    border-top: 2px solid var(--line);
  }
  .hint {
    margin: 4px 0 14px;
    font-size: 0.85rem;
  }
  .bay {
    position: relative;
    user-select: none;
  }
  svg {
    display: block;
    position: absolute;
    inset: 0;
  }
  path {
    fill: none;
    stroke-linecap: round;
  }
  .cable {
    stroke-width: 4;
    pointer-events: none;
    transition: opacity 0.15s;
  }
  .cable.faded {
    opacity: 0.2;
  }
  .cable.picked {
    stroke-width: 7;
  }
  .cable.loose {
    stroke-dasharray: 2 9;
  }
  .cable.loose.plugged {
    stroke-dasharray: none;
  }
  .hit {
    stroke: transparent;
    stroke-width: 22;
    pointer-events: stroke;
    cursor: pointer;
    outline: none;
  }
  .hit:hover {
    stroke: rgb(255 255 255 / 0.08);
  }
  .hit:focus-visible {
    stroke: rgb(255 255 255 / 0.25);
  }
  .hit.locked {
    pointer-events: none;
  }
  .end {
    position: absolute;
    display: grid;
    align-content: center;
    min-height: 0;
    padding: 2px 16px 2px 10px;
    border: 2px solid var(--ch);
    color: var(--ch);
    line-height: 1.15;
    text-align: left;
    cursor: grab;
    /* A vertical swipe on the name still scrolls the page; the port takes every direction. */
    touch-action: pan-y;
  }
  .end.outputs {
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    column-gap: 6px;
    padding: 2px 10px 2px 16px;
    text-align: right;
  }
  .narrow .outputs .slot,
  .narrow .outputs strong {
    grid-column: 1 / -1;
  }
  .end:active {
    cursor: grabbing;
  }
  .end:disabled {
    opacity: 1; /* the routing stays readable in read-only */
    cursor: default;
  }
  .slot {
    font-size: 0.7rem;
  }
  /* The inputs an output receives, by name, each in its own colour: on two lines at most (the
     height layout() reserves), so two per line when there are more than two. */
  .sources {
    display: flex;
    flex-wrap: wrap;
    grid-column: 1 / -1;
    gap: 2px 3px;
    min-width: 0;
    height: 34px;
    align-content: start;
  }
  .source {
    max-width: 100%;
    padding: 0 5px;
    border-radius: 4px;
    background: var(--in);
    color: #000;
    font-size: 0.7rem;
    font-weight: 700;
    line-height: 16px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .many .source {
    max-width: calc(50% - 1.5px);
  }
  .narrow .outputs {
    padding-right: 6px;
  }
  .narrow .sources {
    justify-content: end;
  }
  .narrow .source {
    padding: 0 3px;
  }
  .narrow .many .source {
    text-overflow: clip; /* about four letters: an ellipsis would take half of them */
  }
  .slot,
  strong {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .wanted {
    border-style: dashed;
  }
  .armed,
  .target {
    border-style: solid;
    background: color-mix(in srgb, var(--ch) 28%, var(--panel-2));
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--ch) 45%, transparent);
  }
  /* The port: a dot on the inner edge, in a larger touch area. */
  .port {
    position: absolute;
    top: 50%;
    width: 40px;
    height: calc(100% + 8px);
    transform: translateY(-50%);
    touch-action: none;
  }
  .inputs .port {
    right: -21px;
  }
  .outputs .port {
    left: -21px;
  }
  .port::after {
    content: "";
    position: absolute;
    top: 50%;
    left: 50%;
    width: 14px;
    height: 14px;
    box-sizing: border-box;
    border: 3px solid var(--ch);
    border-radius: 50%;
    background: var(--bg);
    transform: translate(-50%, -50%);
  }
  .used .port::after {
    background: var(--ch);
  }
  .unplug {
    position: absolute;
    width: 40px;
    min-height: 40px;
    padding: 0;
    border-radius: 50%;
    border-color: var(--danger);
    background: var(--danger);
    color: #fff;
    font-weight: 700;
    transform: translate(-50%, -50%);
    box-shadow: 0 2px 10px #000a;
  }
  /* Short screen (a phone in landscape): every output on screen, one line per channel. */
  @media (max-height: 499px) {
    h2,
    .same {
      display: none;
    }
    header {
      margin-bottom: 2px;
    }
    header :global(.chips button) {
      min-height: 30px;
    }
    .hint {
      margin: 0 0 4px;
      font-size: 0.75rem;
    }
    .end {
      grid-auto-flow: column;
      justify-content: start;
      align-items: center;
      gap: 8px;
    }
    .end.outputs {
      grid-template-columns: minmax(0, auto) auto minmax(0, auto);
      justify-content: end;
    }
    .sources,
    .many .source {
      max-width: none;
    }
    .sources {
      flex-wrap: nowrap;
      grid-column: auto;
      order: -1; /* beside the port */
      height: auto;
    }
    .source {
      min-width: 0;
    }
  }
</style>
