'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbort } from './http';

export type LoadStatus = 'idle' | 'loading' | 'refreshing' | 'success' | 'empty' | 'error';

export interface ApiState<T> {
  status: LoadStatus;
  data: T | null;
  error: ApiError | null;
  /** Time of the last successful response. */
  updatedAt: number | null;
  reload: () => void;
}

function toApiError(e: unknown): ApiError {
  return e instanceof ApiError ? e : new ApiError('server', e instanceof Error ? e.message : String(e));
}

/**
 * Fetches when `key` changes (and on reload). Earlier requests are aborted, so a
 * slow stale response can never overwrite a newer one. While refreshing, the
 * previous data stays visible and status is 'refreshing'; on error the data is
 * cleared so stale values are never presented as the current result.
 */
export function useApi<T>(
  fetcher: ((signal: AbortSignal) => Promise<T>) | null,
  key: string,
  isEmpty?: (data: T) => boolean,
): ApiState<T> {
  const [state, setState] = useState<Omit<ApiState<T>, 'reload'>>({
    status: 'idle', data: null, error: null, updatedAt: null,
  });
  const [nonce, setNonce] = useState(0);
  const fetcherRef = useRef(fetcher);
  const emptyRef = useRef(isEmpty);
  useEffect(() => {
    fetcherRef.current = fetcher;
    emptyRef.current = isEmpty;
  });

  const enabled = fetcher !== null;
  useEffect(() => {
    const f = fetcherRef.current;
    if (!enabled || !f) return;
    const controller = new AbortController();
    let active = true;
    Promise.resolve()
      .then(() => {
        if (!active) return undefined;
        setState((s) => ({ ...s, status: s.data !== null ? 'refreshing' : 'loading', error: null }));
        return f(controller.signal);
      })
      .then((data) => {
        if (!active || data === undefined) return;
        const empty = emptyRef.current ? emptyRef.current(data) : false;
        setState({ status: empty ? 'empty' : 'success', data, error: null, updatedAt: Date.now() });
      })
      .catch((e: unknown) => {
        if (!active || isAbort(e)) return;
        setState({ status: 'error', data: null, error: toApiError(e), updatedAt: null });
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [enabled, key, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { ...state, reload };
}

/** Runs an action on demand (button click) with the same status model. */
export function useAction<A extends unknown[], T>(action: (signal: AbortSignal, ...args: A) => Promise<T>) {
  const [status, setStatus] = useState<'idle' | 'running' | 'success' | 'error'>('idle');
  const [error, setError] = useState<ApiError | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const actionRef = useRef(action);
  useEffect(() => {
    actionRef.current = action;
  });
  useEffect(() => () => controllerRef.current?.abort(), []);

  const run = useCallback(async (...args: A): Promise<T | undefined> => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setStatus('running');
    setError(null);
    try {
      const out = await actionRef.current(controller.signal, ...args);
      if (controllerRef.current === controller) setStatus('success');
      return out;
    } catch (e) {
      if (isAbort(e)) return undefined;
      if (controllerRef.current === controller) {
        setError(toApiError(e));
        setStatus('error');
      }
      return undefined;
    }
  }, []);

  const cancel = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setStatus('idle');
  }, []);

  return { run, cancel, status, error, running: status === 'running' };
}
