'use client';

import React from 'react';
import type { ApiError, ApiErrorKind } from '../../lib/http';

const KIND_COPY: Record<ApiErrorKind, { title: string; icon: string }> = {
  network: { title: 'API unavailable', icon: 'cloud_off' },
  timeout: { title: 'Request timed out', icon: 'hourglass_disabled' },
  aborted: { title: 'Request cancelled', icon: 'cancel' },
  unauthorized: { title: 'Session expired', icon: 'lock' },
  forbidden: { title: 'Not allowed', icon: 'block' },
  invalid_request: { title: 'Invalid request', icon: 'rule' },
  not_found: { title: 'Not found', icon: 'search_off' },
  conflict: { title: 'Conflict', icon: 'error' },
  unavailable: { title: 'Service not ready', icon: 'cloud_off' },
  server: { title: 'Backend computation failed', icon: 'report' },
  invalid_response: { title: 'Unexpected response', icon: 'data_alert' },
};

export function errorTitle(e: ApiError): string {
  return KIND_COPY[e.kind]?.title ?? 'Request failed';
}

const box = 'rounded-xl border p-6 text-center flex flex-col items-center justify-center gap-2';

export function LoadingState({ label = 'Loading…', compact = false }: { label?: string; compact?: boolean }) {
  if (compact) {
    return (
      <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-muted">
        <span aria-hidden="true" className="h-3.5 w-3.5 rounded-full border-2 border-line border-t-accent animate-spin" />
        <span>{label}</span>
      </div>
    );
  }
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-2.5 rounded-xl border border-line bg-card p-5">
      <span className="text-xs text-muted">{label}</span>
      <div aria-hidden="true" className="h-3 w-3/4 animate-pulse rounded bg-elevated" />
      <div aria-hidden="true" className="h-3 w-full animate-pulse rounded bg-elevated" />
      <div aria-hidden="true" className="h-3 w-1/2 animate-pulse rounded bg-elevated" />
    </div>
  );
}

export function EmptyState({ title, children, icon = 'inbox', action }: {
  title: string; children?: React.ReactNode; icon?: string; action?: React.ReactNode;
}) {
  void icon;
  return (
    <div className={`${box} border-dashed border-line bg-bg/40`}>
      <span className="text-sm font-medium text-fg-2">{title}</span>
      {children && <p className="max-w-md text-xs text-muted">{children}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry, compact = false }: { error: ApiError; onRetry?: () => void; compact?: boolean }) {
  const copy = KIND_COPY[error.kind] ?? { title: 'Request failed', icon: 'error' };
  if (compact) {
    return (
      <div role="alert" className="flex items-start gap-2 rounded-lg border border-danger/40 bg-danger/10 p-3 text-xs text-red-200">
        <span><strong className="font-semibold text-red-100">{copy.title}.</strong> {error.message}</span>
        {onRetry && error.kind !== 'unauthorized' && (
          <button type="button" onClick={onRetry} className="ml-auto font-medium text-red-100 underline cursor-pointer">Retry</button>
        )}
      </div>
    );
  }
  return (
    <div role="alert" className={`${box} border-danger/40 bg-danger/10`}>
      <span className="text-sm font-semibold text-fg">{copy.title}</span>
      <p className="max-w-md text-xs text-red-200">{error.message}</p>
      {onRetry && error.kind !== 'unauthorized' && (
        <button type="button" onClick={onRetry}
          className="mt-1 h-8 rounded-lg border border-line bg-elevated px-3 text-xs font-medium text-fg cursor-pointer">
          Retry
        </button>
      )}
    </div>
  );
}

export function RefreshingBadge({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <span role="status" className="inline-flex items-center gap-1 text-[11px] text-muted">
      <span aria-hidden="true" className="h-3 w-3 rounded-full border-2 border-line border-t-accent animate-spin" /> refreshing
    </span>
  );
}

export function FieldError({ message }: { message?: string | null }) {
  if (!message) return null;
  return <span role="alert" className="text-xs text-danger">{message}</span>;
}
