import type { AttemptState } from "./types";

/** Thrown for every failed call. `network` = no HTTP response at all (offline, backend down). */
export class ApiFailure extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public extra: { fields?: { loc: string[]; message: string }[]; current?: unknown; missing?: unknown } = {},
    public network = false,
  ) {
    super(message);
  }
}

export async function api<T>(method: "GET" | "POST" | "PUT", path: string, body?: unknown, keepalive = false): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      cache: "no-store",
      keepalive, // lets a request started while the page is closing finish (bodies are capped at 64 KB server-side)
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiFailure(0, "NETWORK", "The server could not be reached.", {}, true);
  }
  if (res.ok) return (await res.json()) as T;
  let err: { code?: string; message?: string; fields?: never; current?: unknown; missing?: unknown } = {};
  try {
    err = (await res.json()).error ?? {};
  } catch {
    /* non-JSON error (proxy page): fall through to generic */
  }
  throw new ApiFailure(res.status, err.code ?? `HTTP_${res.status}`, err.message ?? `Request failed (${res.status}).`, err);
}

export const startAttempt = () => api<AttemptState>("POST", "/attempts");
export const currentAttempt = () => api<AttemptState>("GET", "/attempts/current");
