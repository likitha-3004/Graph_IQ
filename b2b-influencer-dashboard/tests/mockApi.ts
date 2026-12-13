import { vi } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';

/** Real backend responses captured from the FastAPI app (see tests/fixtures/README.md). */
export function fixture<T = Record<string, unknown>>(name: string): T {
  return JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'api', `${name}.json`), 'utf8')) as T;
}

export interface Call {
  method: string;
  path: string;
  query: URLSearchParams;
  body: unknown;
  headers: Record<string, string>;
}

type Reply = { status?: number; body?: unknown } | Promise<{ status?: number; body?: unknown }>;
export type Handler = (call: Call) => Reply;

/**
 * Installs a fetch mock. Routes are "METHOD /path/prefix"; the longest matching
 * prefix wins. Unmatched requests fail loudly so a test can never pass on a
 * request it did not expect.
 */
export function mockApi(routes: Record<string, Handler | { status?: number; body?: unknown }>) {
  const calls: Call[] = [];
  const keys = Object.keys(routes).sort((a, b) => b.length - a.length);
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(typeof input === 'string' ? input : input.toString(), 'http://localhost');
    const method = (init?.method ?? 'GET').toUpperCase();
    let body: unknown = undefined;
    if (typeof init?.body === 'string') {
      try { body = JSON.parse(init.body); } catch { body = Object.fromEntries(new URLSearchParams(init.body)); }
    }
    const call: Call = { method, path: url.pathname, query: url.searchParams, body, headers: (init?.headers ?? {}) as Record<string, string> };
    calls.push(call);
    if (init?.signal?.aborted) throw new DOMException('aborted', 'AbortError');
    const key = keys.find((k) => {
      const [m, p] = k.split(' ');
      return m === method && url.pathname.startsWith(p);
    });
    if (!key) throw new Error(`Unexpected request: ${method} ${url.pathname}`);
    const route = routes[key];
    const reply = await (typeof route === 'function' ? route(call) : route);
    return new Response(reply.body === undefined ? '' : JSON.stringify(reply.body), {
      status: reply.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fn);
  return { calls, fn, callsTo: (method: string, p: string) => calls.filter((c) => c.method === method && c.path.startsWith(p)) };
}

/** Routes every dashboard view needs at start-up. */
export function baseRoutes() {
  return {
    'GET /health': { body: fixture('health') },
    'GET /ready': { body: fixture('ready') },
    'GET /api/auth/me': { body: fixture('me') },
    'GET /api/v1/niches': { body: fixture('niches') },
    'GET /api/v1/dataset/metadata': { body: fixture('metadata') },
    // the Dashboard page (default section)
    'GET /api/v1/dashboard/summary': { body: fixture('dashboard') },
    'GET /api/v1/campaigns': { body: { count: 0, items: [] } },
  };
}
