/**
 * The one place that talks HTTP to the GraphIQ backend.
 *
 * - API base URL and timeouts are configured here only.
 * - The bearer token is attached to every authenticated call from one store.
 * - Every non-2xx response, network failure, timeout or malformed body becomes an
 *   ApiError with a `kind` the UI can render (see components/ui/StatePanel.tsx).
 * - Any 401 on an authenticated call triggers the registered unauthorized handler,
 *   which page.tsx uses to clear the session and show the sign-in screen.
 * - Successful bodies are validated against the backend schema before use.
 */
import { SchemaError, validateResponse, type SchemaName } from './validate';

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? '').replace(/\/+$/, '');
export const DEFAULT_TIMEOUT_MS = 30_000;
export const LONG_TIMEOUT_MS = 120_000;

export type ApiErrorKind =
  | 'network'          // backend unreachable
  | 'timeout'          // no response in time
  | 'aborted'          // cancelled by the caller (component unmounted, new request)
  | 'unauthorized'     // 401: missing/expired/revoked session
  | 'forbidden'        // 403: signed in but not allowed (disabled account, admin-only)
  | 'invalid_request'  // 400/422: the request was rejected
  | 'not_found'        // 404
  | 'conflict'         // 409
  | 'unavailable'      // 503: graph/user store not ready
  | 'server'           // 5xx: backend computation failure
  | 'invalid_response'; // 2xx body that does not match the contract

export class ApiError extends Error {
  constructor(
    public kind: ApiErrorKind,
    message: string,
    public status?: number,
    public detail?: unknown,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export function isAbort(e: unknown): boolean {
  return e instanceof ApiError && e.kind === 'aborted';
}

// ── session token store ────────────────────────────────────────────────
let authToken: string | null = null;
let unauthorizedHandler: ((reason: string) => void) | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}
export function getAuthToken(): string | null {
  return authToken;
}
/** Registers the global 401 handler; returns an unsubscribe function. */
export function onUnauthorized(handler: (reason: string) => void): () => void {
  unauthorizedHandler = handler;
  return () => {
    if (unauthorizedHandler === handler) unauthorizedHandler = null;
  };
}

// ── request ────────────────────────────────────────────────────────────
export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  json?: unknown;
  form?: Record<string, string>;
  query?: Record<string, string | number | boolean | null | undefined>;
  /** Response schema the body must match (from the OpenAPI components). */
  schema: SchemaName;
  /** Attach the bearer token and treat 401 as session expiry (default true). */
  auth?: boolean;
  signal?: AbortSignal;
  timeoutMs?: number;
  /** Accept these non-2xx statuses as a validated body instead of an error (e.g. /ready 503). */
  acceptStatus?: number[];
}

function kindFor(status: number): ApiErrorKind {
  if (status === 401) return 'unauthorized';
  if (status === 403) return 'forbidden';
  if (status === 400 || status === 422) return 'invalid_request';
  if (status === 404) return 'not_found';
  if (status === 409) return 'conflict';
  if (status === 503) return 'unavailable';
  return 'server';
}

export function detailMessage(detail: unknown, fallback: string): string {
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((d) => {
        if (!d || typeof d !== 'object') return '';
        const { loc, msg } = d as { loc?: unknown[]; msg?: string };
        const field = Array.isArray(loc) ? loc.filter((x) => x !== 'body' && x !== 'query').join('.') : '';
        return [field, msg].filter(Boolean).join(': ');
      })
      .filter(Boolean);
    if (parts.length) return parts.join('; ');
  }
  return fallback;
}

export async function request<T>(path: string, opts: RequestOptions): Promise<T> {
  const auth = opts.auth ?? true;
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (auth && authToken) headers.Authorization = `Bearer ${authToken}`;
  let body: string | undefined;
  if (opts.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.json);
  } else if (opts.form) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded';
    body = new URLSearchParams(opts.form).toString();
  }
  let url = `${API_BASE}${path}`;
  if (opts.query) {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(opts.query)) if (v !== undefined && v !== null && v !== '') q.set(k, String(v));
    const qs = q.toString();
    if (qs) url += `?${qs}`;
  }

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, opts.timeoutMs ?? DEFAULT_TIMEOUT_MS);
  const onAbort = () => controller.abort();
  if (opts.signal) {
    if (opts.signal.aborted) controller.abort();
    else opts.signal.addEventListener('abort', onAbort, { once: true });
  }

  let res: Response;
  try {
    res = await fetch(url, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body, signal: controller.signal });
  } catch (e) {
    if (timedOut) throw new ApiError('timeout', `The server did not respond within ${Math.round((opts.timeoutMs ?? DEFAULT_TIMEOUT_MS) / 1000)} s.`);
    if (controller.signal.aborted) throw new ApiError('aborted', 'Request cancelled.');
    throw new ApiError('network', 'Cannot reach the GraphIQ API. Check that the backend is running.', undefined, String(e));
  } finally {
    clearTimeout(timer);
    opts.signal?.removeEventListener('abort', onAbort);
  }

  let data: unknown = undefined;
  const text = await res.text().catch(() => '');
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = undefined;
    }
  }

  if (!res.ok && !(opts.acceptStatus ?? []).includes(res.status)) {
    const detail = data && typeof data === 'object' ? (data as { detail?: unknown }).detail : undefined;
    const kind = kindFor(res.status);
    const err = new ApiError(kind, detailMessage(detail, `Request failed (HTTP ${res.status}).`), res.status, detail);
    if (kind === 'unauthorized' && auth && authToken && unauthorizedHandler) {
      unauthorizedHandler(err.message);
    }
    throw err;
  }
  if (data === undefined) {
    throw new ApiError('invalid_response', 'The server returned an empty or non-JSON response.', res.status);
  }
  try {
    return validateResponse<T>(opts.schema, data);
  } catch (e) {
    if (e instanceof SchemaError) {
      throw new ApiError('invalid_response', `Unexpected response from the server (${e.schema}).`, res.status, e.problems);
    }
    throw e;
  }
}
