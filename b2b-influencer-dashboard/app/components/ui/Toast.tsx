'use client';

/**
 * Non-blocking feedback for completed actions (saved, deleted, failed).
 * Used instead of browser alert dialogs: toasts are announced to screen readers (status for
 * success/info, alert for errors), dismiss themselves and can be closed.
 */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

export type ToastKind = 'success' | 'error' | 'info';
interface ToastItem { id: number; kind: ToastKind; message: string }

interface ToastApi {
  show: (kind: ToastKind, message: string) => void;
  success: (message: string) => void;
  error: (message: string) => void;
  info: (message: string) => void;
}

const Ctx = createContext<ToastApi | null>(null);
const DURATION: Record<ToastKind, number> = { success: 5000, info: 5000, error: 9000 };
const ICON: Record<ToastKind, typeof CheckCircle2> = { success: CheckCircle2, error: AlertCircle, info: Info };
const TONE: Record<ToastKind, string> = {
  success: 'border-primary/60 text-[#F1F5F9]',
  info: 'border-[#334155] text-[#F1F5F9]',
  error: 'border-red-700/70 text-red-100',
};

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const timers = useRef(new Map<number, ReturnType<typeof setTimeout>>());

  const dismiss = useCallback((id: number) => {
    setItems((list) => list.filter((t) => t.id !== id));
    const t = timers.current.get(id);
    if (t) clearTimeout(t);
    timers.current.delete(id);
  }, []);

  const show = useCallback((kind: ToastKind, message: string) => {
    const id = nextId.current++;
    // keep at most four visible; the oldest goes first
    setItems((list) => [...list.slice(-3), { id, kind, message }]);
    timers.current.set(id, setTimeout(() => dismiss(id), DURATION[kind]));
  }, [dismiss]);

  useEffect(() => {
    const map = timers.current;
    return () => { map.forEach((t) => clearTimeout(t)); map.clear(); };
  }, []);

  const api = useMemo<ToastApi>(() => ({
    show,
    success: (m) => show('success', m),
    error: (m) => show('error', m),
    info: (m) => show('info', m),
  }), [show]);

  return (
    <Ctx.Provider value={api}>
      {children}
      <div className="fixed bottom-4 right-4 left-4 sm:left-auto z-[100] flex flex-col gap-2 sm:w-96 pointer-events-none" data-testid="toasts">
        {items.map((t) => (
          <div key={t.id} role={t.kind === 'error' ? 'alert' : 'status'} aria-live={t.kind === 'error' ? 'assertive' : 'polite'}
            className={`toast-in pointer-events-auto flex items-start gap-2 rounded-lg border bg-surface-container-high/95 backdrop-blur px-3 py-2.5 shadow-xl text-xs font-body ${TONE[t.kind]}`}>
            {(() => { const I = ICON[t.kind]; return <I className={`h-4 w-4 shrink-0 ${t.kind === 'error' ? 'text-danger' : t.kind === 'success' ? 'text-success' : 'text-sky'}`} aria-hidden="true" />; })()}
            <span className="flex-1 break-words">{t.message}</span>
            <button type="button" onClick={() => dismiss(t.id)} aria-label="Dismiss notification" title="Dismiss"
              className="text-outline hover:text-[#F1F5F9] p-1 -m-1 rounded cursor-pointer">
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast(): ToastApi {
  const v = useContext(Ctx);
  if (!v) throw new Error('useToast must be used inside <ToastProvider>');
  return v;
}
