'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { cancelJob, getJob, startCompareJob, type CompareRequest, type CompareResponse } from './api';
import { ApiError, isAbort } from './http';

export type CompareJobState =
  | { phase: 'idle' }
  | { phase: 'submitting' }
  | { phase: 'running'; jobId: string; status: string; startedAt: number }
  | { phase: 'done'; result: CompareResponse }
  | { phase: 'cancelled' }
  | { phase: 'error'; error: ApiError };

const POLL_MS = 1000;

/**
 * Runs the backend comparison as a background job (POST /optimize/compare/jobs),
 * polls GET /jobs/{id} and supports DELETE /jobs/{id} cancellation. Polling stops
 * when the component unmounts.
 */
export function useCompareJob(onDone?: (result: CompareResponse, request: CompareRequest) => void) {
  const [state, setState] = useState<CompareJobState>({ phase: 'idle' });
  const run = useRef(0);
  const doneRef = useRef(onDone);
  useEffect(() => {
    doneRef.current = onDone;
  });
  useEffect(() => () => { run.current += 1; }, []);

  const start = useCallback(async (request: CompareRequest) => {
    const my = ++run.current;
    const controller = new AbortController();
    setState({ phase: 'submitting' });
    try {
      const job = await startCompareJob(request, { signal: controller.signal });
      const startedAt = Date.now();
      setState({ phase: 'running', jobId: job.job_id, status: job.status, startedAt });
      while (run.current === my) {
        await new Promise((r) => setTimeout(r, POLL_MS));
        if (run.current !== my) return;
        const st = await getJob(job.job_id);
        if (run.current !== my) return;
        if (st.status === 'completed') {
          if (!st.result) throw new ApiError('invalid_response', 'The comparison finished without a result.');
          setState({ phase: 'done', result: st.result });
          doneRef.current?.(st.result, request);
          return;
        }
        if (st.status === 'failed') {
          throw new ApiError('server', st.error || 'The comparison failed on the server.');
        }
        if (st.status === 'cancelled') {
          setState({ phase: 'cancelled' });
          return;
        }
        setState({ phase: 'running', jobId: job.job_id, status: st.status, startedAt });
      }
    } catch (e) {
      if (run.current !== my || isAbort(e)) return;
      setState({ phase: 'error', error: e instanceof ApiError ? e : new ApiError('server', String(e)) });
    }
  }, []);

  const cancel = useCallback(async () => {
    const current = state;
    run.current += 1; // stop polling immediately
    setState({ phase: 'cancelled' });
    if (current.phase === 'running') {
      try {
        await cancelJob(current.jobId);
      } catch {
        /* the job may already have finished; nothing else to do */
      }
    }
  }, [state]);

  const busy = state.phase === 'submitting' || state.phase === 'running';
  return { state, start, cancel, busy };
}
