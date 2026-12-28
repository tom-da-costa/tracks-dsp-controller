import type { Environment } from "vitest/runtime";

// The unit tests' environment: Node without a DOM, but with Svelte compiled as for the browser.
// Vitest's own "node" environment compiles for the server, where $effect does nothing.
export default {
  name: "svelte-client",
  viteEnvironment: "client",
  setup: () => ({ teardown() {} }),
} satisfies Environment;
