'use client';

/**
 * Hash routing for the signed-in app (#/overview, #/explorer?q=user_1 …).
 * The app is a single Next.js page, so the hash gives every section a URL,
 * working back/forward buttons and deep links without a server route per page.
 */
import { useCallback, useEffect, useState } from 'react';

export type RouteId =
  | 'overview' | 'topology' | 'explorer'
  | 'analytics' | 'communities' | 'propagation' | 'relevance'
  | 'optimizer' | 'comparison' | 'monte-carlo'
  | 'campaigns' | 'reports' | 'settings';

export const ROUTE_IDS: RouteId[] = ['overview', 'topology', 'explorer', 'analytics', 'communities', 'propagation', 'relevance',
  'optimizer', 'comparison', 'monte-carlo', 'campaigns', 'reports', 'settings'];

export interface Route { id: RouteId; params: URLSearchParams }

export function parseHash(hash: string, fallback: RouteId = 'overview'): Route {
  const raw = hash.replace(/^#\/?/, '');
  const [path, query = ''] = raw.split('?');
  const id = (ROUTE_IDS as string[]).includes(path) ? (path as RouteId) : fallback;
  return { id, params: new URLSearchParams(query) };
}

export function hrefFor(id: RouteId, params?: Record<string, string | number | null | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params ?? {})) if (v !== null && v !== undefined && v !== '') q.set(k, String(v));
  const s = q.toString();
  return `#/${id}${s ? `?${s}` : ''}`;
}

export type Navigate = (id: RouteId, params?: Record<string, string | number | null | undefined>) => void;

export function useHashRoute(initial: RouteId = 'overview'): { route: Route; navigate: Navigate } {
  const [route, setRoute] = useState<Route>(() =>
    typeof window === 'undefined' ? { id: initial, params: new URLSearchParams() } : parseHash(window.location.hash, initial));
  useEffect(() => {
    const on = () => setRoute(parseHash(window.location.hash, initial));
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, [initial]);
  const navigate = useCallback<Navigate>((id, params) => {
    const href = hrefFor(id, params);
    if (window.location.hash !== href) window.location.hash = href;
    setRoute(parseHash(href, initial));
  }, [initial]);
  return { route, navigate };
}
