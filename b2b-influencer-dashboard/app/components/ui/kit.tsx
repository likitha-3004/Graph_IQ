'use client';

/**
 * GraphIQ UI kit. Every page is composed from these pieces so spacing, radii,
 * colours (design tokens in globals.source.css) and interaction states match.
 */
import React, { useEffect, useId, useRef } from 'react';
import { Info, Loader2, X, type LucideIcon } from 'lucide-react';

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ');

// ── form control classes ────────────────────────────────────────────────
export const inputCls = 'h-9 min-w-0 rounded-lg bg-bg border border-line px-3 text-sm text-fg placeholder:text-faint '
  + 'focus:border-accent focus:outline-none disabled:opacity-50';
export const selectCls = `${inputCls} pr-8 cursor-pointer`;
export const labelCls = 'text-xs font-medium text-muted';
export const thCls = 'px-3 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-muted whitespace-nowrap';
export const tdCls = 'px-3 py-2.5 text-sm text-fg-2 whitespace-nowrap';
export const numCls = 'font-mono tabular-nums';

// ── layout ──────────────────────────────────────────────────────────────
export function PageHeader({ title, description, actions, eyebrow }: {
  title: string; description?: React.ReactNode; actions?: React.ReactNode; eyebrow?: string;
}) {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div className="min-w-0 max-w-3xl">
        {eyebrow && <div className="text-xs font-medium text-accent mb-1">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-tight text-fg">{title}</h1>
        {description && <p className="mt-1 text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Card({ title, subtitle, actions, children, className, bodyClassName, tip, id, testId }: {
  title?: React.ReactNode; subtitle?: React.ReactNode; actions?: React.ReactNode; children?: React.ReactNode;
  className?: string; bodyClassName?: string; tip?: string; id?: string; testId?: string;
}) {
  return (
    <section id={id} data-testid={testId} aria-label={typeof title === 'string' ? title : undefined}
      className={cx('min-w-0 rounded-xl border border-line bg-card', className)}>
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-2 px-4 pt-4 sm:px-5">
          <div className="min-w-0">
            {title && (
              <h2 className="flex items-center gap-1.5 text-sm font-semibold text-fg">
                {title}{tip && <InfoTip text={tip} />}
              </h2>
            )}
            {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={cx('p-4 sm:p-5', title || actions ? 'pt-3 sm:pt-3' : '', bodyClassName)}>{children}</div>
    </section>
  );
}

// ── buttons ─────────────────────────────────────────────────────────────
type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';
const VARIANT: Record<Variant, string> = {
  primary: 'bg-accent text-on-accent hover:bg-accent-hover border border-transparent font-semibold',
  secondary: 'bg-elevated text-fg border border-line hover:border-line-strong',
  ghost: 'text-fg-2 hover:text-fg hover:bg-elevated border border-transparent',
  danger: 'bg-danger text-white hover:brightness-110 border border-transparent font-semibold',
};

export function Button({ variant = 'secondary', size = 'md', icon: Icon, loading, children, className, ...rest }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: 'sm' | 'md'; icon?: LucideIcon; loading?: boolean }) {
  return (
    <button type="button" {...rest} disabled={rest.disabled || loading} aria-busy={loading || undefined}
      className={cx('inline-flex items-center justify-center gap-1.5 rounded-lg transition-colors cursor-pointer whitespace-nowrap',
        'disabled:opacity-50 disabled:cursor-not-allowed', size === 'sm' ? 'h-8 px-2.5 text-xs' : 'h-9 px-3.5 text-sm',
        VARIANT[variant], className)}>
      {loading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : Icon ? <Icon className="h-4 w-4" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}

/** Icon-only button: always has an accessible name and a tooltip. */
export function IconButton({ label, icon: Icon, className, ...rest }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string; icon: LucideIcon }) {
  return (
    <button type="button" aria-label={label} title={label} {...rest}
      className={cx('inline-flex h-8 w-8 items-center justify-center rounded-lg text-muted hover:text-fg hover:bg-elevated',
        'disabled:opacity-40 cursor-pointer', className)}>
      <Icon className="h-4 w-4" aria-hidden="true" />
    </button>
  );
}

// ── small pieces ────────────────────────────────────────────────────────
type Tone = 'neutral' | 'accent' | 'sky' | 'violet' | 'success' | 'warning' | 'danger';
const TONE: Record<Tone, string> = {
  neutral: 'bg-elevated text-fg-2 border-line',
  accent: 'bg-accent/10 text-accent-soft border-accent/30',
  sky: 'bg-sky/10 text-sky border-sky/30',
  violet: 'bg-violet/10 text-violet border-violet/30',
  success: 'bg-success/10 text-success border-success/30',
  warning: 'bg-warning/10 text-warning border-warning/30',
  danger: 'bg-danger/10 text-danger border-danger/30',
};
export function Badge({ tone = 'neutral', children, title }: { tone?: Tone; children: React.ReactNode; title?: string }) {
  return <span title={title} className={cx('inline-flex items-center gap-1 whitespace-nowrap rounded-md border px-1.5 py-0.5 text-[11px] font-medium', TONE[tone])}>{children}</span>;
}

/** Explains a technical metric. Opens on hover and on keyboard focus; the text is also the button's description. */
export function InfoTip({ text, label = 'About this metric' }: { text: string; label?: string }) {
  const id = useId();
  return (
    <span className="group relative inline-flex">
      <button type="button" aria-label={label} aria-describedby={id}
        className="inline-flex h-4 w-4 items-center justify-center rounded text-faint hover:text-fg-2 cursor-help">
        <Info className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      <span id={id} role="tooltip"
        className="pointer-events-none absolute left-1/2 top-full z-50 mt-1.5 hidden w-64 max-w-[calc(100vw-2rem)] -translate-x-1/2 rounded-lg border border-line bg-elevated px-3 py-2 text-xs font-normal normal-case tracking-normal text-fg-2 shadow-xl group-hover:block group-focus-within:block">
        {text}
      </span>
    </span>
  );
}

export function Kpi({ label, value, sub, tip, icon: Icon, testId, tone = 'accent' }: {
  label: string; value: React.ReactNode; sub?: React.ReactNode; tip?: string; icon?: LucideIcon; testId?: string; tone?: 'accent' | 'sky' | 'violet';
}) {
  const toneCls = tone === 'sky' ? 'text-sky bg-sky/10' : tone === 'violet' ? 'text-violet bg-violet/10' : 'text-accent bg-accent/10';
  return (
    <div className="min-w-0 rounded-xl border border-line bg-card p-4" data-testid={testId}>
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 text-xs font-medium text-muted">{label}{tip && <InfoTip text={tip} label={`About ${label}`} />}</span>
        {Icon && <span className={cx('flex h-7 w-7 items-center justify-center rounded-lg', toneCls)}><Icon className="h-4 w-4" aria-hidden="true" /></span>}
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight text-fg tabular-nums">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-muted">{sub}</div>}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cx('animate-pulse rounded-md bg-elevated', className)} />;
}

export function SkeletonBlock({ rows = 4, label = 'Loading…' }: { rows?: number; label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-2">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className={cx('h-4', i % 3 === 2 ? 'w-2/3' : 'w-full')} />)}
    </div>
  );
}

export function KpiSkeleton({ count = 4 }: { count?: number }) {
  return (
    <>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="rounded-xl border border-line bg-card p-4" aria-hidden="true">
          <Skeleton className="h-3 w-24" /><Skeleton className="mt-3 h-7 w-20" /><Skeleton className="mt-2 h-3 w-32" />
        </div>
      ))}
    </>
  );
}

/** A capability the backend does not provide, stated plainly instead of being simulated. */
export function Unavailable({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line bg-bg/40 p-4 text-sm" data-testid="unavailable">
      <div className="flex items-center gap-2 font-medium text-fg-2"><Badge tone="neutral">Not available</Badge>{title}</div>
      <p className="mt-1.5 text-xs text-muted">{children}</p>
    </div>
  );
}

export function Field({ label, htmlFor, children, hint, error }: {
  label: string; htmlFor?: string; children: React.ReactNode; hint?: string; error?: string | null;
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <label htmlFor={htmlFor} className={labelCls}>{label}</label>
      {children}
      {error ? <span role="alert" className="text-xs text-danger">{error}</span> : hint ? <span className="text-xs text-faint">{hint}</span> : null}
    </div>
  );
}

export function Tabs<T extends string>({ tabs, value, onChange, label }: {
  tabs: { id: T; label: string }[]; value: T; onChange: (v: T) => void; label: string;
}) {
  return (
    <div role="tablist" aria-label={label} className="inline-flex max-w-full flex-wrap gap-1 rounded-lg border border-line bg-bg p-1">
      {tabs.map((t) => (
        <button key={t.id} type="button" role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)}
          className={cx('rounded-md px-3 py-1.5 text-xs font-medium cursor-pointer',
            value === t.id ? 'bg-elevated text-fg' : 'text-muted hover:text-fg')}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

/** Side panel for details (influencer profile). Escape and the backdrop close it; focus moves in and back. */
export function Drawer({ open, onClose, title, children, testId }: {
  open: boolean; onClose: () => void; title: string; children: React.ReactNode; testId?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('keydown', onKey); opener?.focus(); };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[80]">
      <div className="absolute inset-0 bg-black/50" aria-hidden="true" onClick={onClose} data-testid="drawer-backdrop" />
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} data-testid={testId}
        className="absolute right-0 top-0 flex h-full w-full max-w-xl flex-col border-l border-line bg-sidebar shadow-2xl focus:outline-none">
        <div className="flex items-center justify-between gap-2 border-b border-line px-5 py-3.5">
          <h2 id={titleId} className="truncate text-base font-semibold text-fg">{title}</h2>
          <IconButton label="Close panel" icon={X} onClick={onClose} />
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

/** Two-column definition list for metric panels. */
export function MetricList({ rows }: { rows: { label: string; value: React.ReactNode; tip?: string }[] }) {
  return (
    <dl className="divide-y divide-line">
      {rows.map((r) => (
        <div key={r.label} className="flex items-center justify-between gap-3 py-2 text-sm">
          <dt className="flex items-center gap-1.5 text-muted">{r.label}{r.tip && <InfoTip text={r.tip} label={`About ${r.label}`} />}</dt>
          <dd className="text-right font-mono tabular-nums text-fg">{r.value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Metric explanations shared by every page, in plain language. */
export const TIPS = {
  pagerank: 'How much attention flows to a creator through the follow graph, counting who follows them and how influential those followers are. Values across all creators sum to 1.',
  betweenness: 'How often a creator sits on the most probable path between two other creators. High values mark bridges between groups.',
  closeness: 'How quickly a creator can reach everyone else along the most probable paths (out-direction).',
  degree: 'Share of all other creators this creator is directly connected to (in + out), as computed by the backend.',
  influence: 'GraphIQ influence score: a weighted blend of normalised PageRank, betweenness and out-degree (weights shown on the Overview). A heuristic ranking, not a spread estimate.',
  spread: 'Expected number of creators activated (seeds included) under the Independent Cascade model, estimated by Monte Carlo simulation.',
  density: 'Edges present divided by all possible directed edges. Influencer graphs are sparse, so this is small.',
  reciprocity: 'Share of relationships that go both ways.',
  modularity: 'Quality of the community split (−0.5 to 1). Above about 0.3 means communities are clearly denser inside than between.',
  meanDegree: 'Average number of connections per creator in one direction. In a directed graph mean in-degree equals mean out-degree.',
  components: 'Groups of creators connected when edge direction is ignored (weak) or followed (strong).',
  ci: '95% confidence interval for the mean spread: the range the true expected spread lies in with 95% confidence given the simulations run.',
  edgeProb: 'Probability that an activated creator activates a given follower in the Independent Cascade model.',
} as const;
