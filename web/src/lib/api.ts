import { apiUrl, fetchInit, isRemote, pageOrigin, setToken } from "./backend";
import { nativeApp } from "./native";

export interface Me {
  client_id: string;
  name: string;
}

export class LoginError extends Error {
  constructor(
    message: string,
    readonly code: string,
    /** logins_blocked: the master's name. */
    readonly owner: string | null = null,
  ) {
    super(message);
  }
}

/** How long a request may wait for the server. A wrong address can otherwise leave it pending
 * for minutes (no answer at all, rather than a refused connection). */
export const REQUEST_TIMEOUT_MS = 8000;

/** fetch, given up after `ms` or when `signal` aborts (the request then rejects). */
export async function fetchWithin(
  url: string,
  init: RequestInit,
  signal?: AbortSignal,
  ms: number = REQUEST_TIMEOUT_MS,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException("timed out", "TimeoutError")), ms);
  const cancel = () => controller.abort(signal?.reason);
  if (signal?.aborted) cancel();
  signal?.addEventListener("abort", cancel, { once: true });
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}

export async function currentSession(): Promise<Me | null> {
  const response = await fetchWithin(apiUrl("/api/session"), fetchInit());
  if (!response.ok) return null;
  return (await response.json()) as Me;
}

/** Whether the session cookie is still valid ("unreachable": no answer from the server). */
export async function sessionState(): Promise<"valid" | "expired" | "unreachable"> {
  try {
    const response = await fetchWithin(apiUrl("/api/session"), fetchInit());
    if (response.ok) return "valid";
    return response.status === 401 ? "expired" : "unreachable";
  } catch {
    return "unreachable";
  }
}

export async function login(pin: string, name: string, signal?: AbortSignal): Promise<Me> {
  const response = await fetchWithin(
    apiUrl("/api/login"),
    fetchInit({
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ pin, name: name || null }),
    }),
    signal,
  );
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as {
      error?: string;
      message?: string;
      owner?: string | null;
    };
    throw new LoginError(body.message ?? "login failed", body.error ?? "error", body.owner ?? null);
  }
  const me = (await response.json()) as Me & { token?: string };
  if (me.token) setToken(me.token); // kept only for another origin (no cookie there)
  return { client_id: me.client_id, name: me.name };
}

export async function logout(): Promise<void> {
  try {
    await fetchWithin(apiUrl("/api/logout"), fetchInit({ method: "POST" }));
  } finally {
    setToken(null);
  }
}

async function healthVersion(url: string, init?: RequestInit): Promise<string | null> {
  try {
    const response = await fetchWithin(url, init ?? {});
    if (!response.ok) return null;
    const body = (await response.json()) as { version?: unknown };
    return typeof body.version === "string" ? body.version : null;
  } catch {
    return null;
  }
}

/** The version of this frontend, when talking to another server than its own: the Android
 * app's, or the server that served the page. Null when it cannot be known. */
export async function frontendVersion(): Promise<string | null> {
  const app = nativeApp();
  if (app) return app.appVersion();
  const origin = pageOrigin();
  if (!isRemote() || origin === null) return null;
  return healthVersion(`${origin}/api/health`, { credentials: "same-origin" });
}
