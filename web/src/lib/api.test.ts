import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchWithin } from "./api";

/** A fetch that never answers, like a wrong address that drops the connection attempt. */
function hangingFetch() {
  return vi.fn(
    (_url: string, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(init.signal?.reason));
      }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("fetchWithin", () => {
  it("gives up when the server does not answer", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", hangingFetch());
    const request = fetchWithin("http://192.0.2.1:8080/api/login", {}, undefined, 8000);
    const outcome = expect(request).rejects.toMatchObject({ name: "TimeoutError" });
    await vi.advanceTimersByTimeAsync(8000);
    await outcome;
  });

  it("stops when the caller aborts", async () => {
    vi.stubGlobal("fetch", hangingFetch());
    const caller = new AbortController();
    const request = fetchWithin("http://192.0.2.1:8080/api/login", {}, caller.signal);
    caller.abort();
    await expect(request).rejects.toBeDefined();
  });

  it("returns the answer of a server that answers", async () => {
    const answer = new Response("{}", { status: 200 });
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(answer)));
    await expect(fetchWithin("/api/session", {})).resolves.toBe(answer);
  });
});
