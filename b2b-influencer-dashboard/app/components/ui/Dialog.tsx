'use client';

/**
 * Accessible modal dialog: aria-modal with a labelled title, focus moves into the
 * dialog on open and returns to the opener on close, Tab is kept inside, and
 * Escape or a click on the backdrop closes it (unless `busy`, so an in-flight
 * request cannot be orphaned by closing its dialog).
 */
import React, { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';

const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';

export function Dialog({ open, title, onClose, children, footer, busy = false, description }: {
  open: boolean;
  title: string;
  onClose: () => void;
  children?: React.ReactNode;
  footer?: React.ReactNode;
  busy?: boolean;
  description?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const descId = useId();
  const busyRef = useRef(busy);
  const closeRef = useRef(onClose);
  useEffect(() => { busyRef.current = busy; closeRef.current = onClose; });

  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const node = ref.current;
    const first = node?.querySelector<HTMLElement>('[data-autofocus]') ?? node?.querySelector<HTMLElement>(FOCUSABLE);
    (first ?? node)?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (!busyRef.current) { e.stopPropagation(); closeRef.current(); }
        return;
      }
      if (e.key !== 'Tab' || !node) return;
      const items = Array.from(node.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (items.length === 0) { e.preventDefault(); return; }
      const [a, z] = [items[0], items[items.length - 1]];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
      else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    };
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      opener?.focus();
    };
  }, [open]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[90] flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/60" aria-hidden="true" data-testid="dialog-backdrop"
        onClick={() => { if (!busy) onClose(); }} />
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={description ? descId : undefined}
        tabIndex={-1}
        className="relative w-full sm:max-w-lg max-h-[90vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl border border-[#334155] bg-surface-container-lowest shadow-2xl p-5 flex flex-col gap-4 focus:outline-none">
        <div className="flex items-start justify-between gap-3">
          <h2 id={titleId} className="font-cinzel text-lg text-[#F1F5F9] font-bold">{title}</h2>
          <button type="button" onClick={onClose} disabled={busy} aria-label="Close dialog" title="Close"
            className="text-outline hover:text-[#F1F5F9] p-1.5 -m-1.5 rounded disabled:opacity-40 cursor-pointer">
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
        {description && <p id={descId} className="text-sm text-on-surface-variant font-body">{description}</p>}
        {children}
        {footer && <div className="flex flex-wrap justify-end gap-2 pt-1">{footer}</div>}
      </div>
    </div>
  );
}
