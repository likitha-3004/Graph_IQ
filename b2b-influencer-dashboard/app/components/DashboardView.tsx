'use client';

/**
 * Signed-in application shell: grouped, collapsible sidebar; top bar with
 * breadcrumb, influencer search, live backend status and the user menu; one
 * page per hash route. Every page reads real API data (see docs/FRONTEND_REPORT.md).
 */
import React, { useEffect, useRef, useState } from 'react';
import {
  BarChart3, Boxes, ChevronsLeft, ChevronsRight, FileDown, FlaskConical, FolderKanban, GitCompareArrows, LayoutDashboard,
  LogOut, Menu, Network, Search, Settings as SettingsIcon, Sigma, Sparkles, Target, Users, Waypoints, X, type LucideIcon,
} from 'lucide-react';
import { getDatasetMetadata, getHealth, getReadiness, getTaxonomy, type UserResponse } from '../lib/api';
import { useApi } from '../lib/useApi';
import { WorkspaceProvider, useWorkspace } from '../lib/workspace';
import { useHashRoute, type Navigate, type RouteId } from '../lib/router';
import { cx, IconButton } from './ui/kit';
import { OverviewPage } from './pages/OverviewPage';
import { TopologyPage } from './pages/TopologyPage';
import { ExplorerPage } from './pages/ExplorerPage';
import { NetworkAnalyticsPage } from './pages/NetworkAnalyticsPage';
import { CommunitiesPage } from './pages/CommunitiesPage';
import { PropagationPage } from './pages/PropagationPage';
import { NLPScorerView } from './NLPScorerView';
import { OptimizerEngineView } from './OptimizerEngineView';
import { OverviewLedger } from './OverviewLedger';
import { MonteCarloPanel } from './MonteCarloPanel';
import { CampaignsView } from './CampaignsView';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

export type NavId = RouteId;
export type NavGroup = 'General' | 'Intelligence' | 'Optimization' | 'Management';

/** One entry per destination; the page heading uses the same label. */
export const NAV: { id: RouteId; label: string; group: NavGroup; icon: LucideIcon; desc: string }[] = [
  { id: 'overview', label: 'Overview', group: 'General', icon: LayoutDashboard, desc: 'Network at a glance' },
  { id: 'topology', label: 'Network Topology', group: 'General', icon: Network, desc: 'Interactive graph' },
  { id: 'explorer', label: 'Influencer Explorer', group: 'General', icon: Users, desc: 'Search and filter creators' },
  { id: 'analytics', label: 'Network Analytics', group: 'Intelligence', icon: BarChart3, desc: 'Structure and centrality' },
  { id: 'communities', label: 'Community Detection', group: 'Intelligence', icon: Boxes, desc: 'Louvain communities' },
  { id: 'propagation', label: 'Influence Propagation', group: 'Intelligence', icon: Waypoints, desc: 'Simulate a seed set' },
  { id: 'relevance', label: 'Campaign Relevance', group: 'Intelligence', icon: Sparkles, desc: 'Keyword and NLP match' },
  { id: 'optimizer', label: 'Budget Optimizer', group: 'Optimization', icon: Target, desc: 'Best creators for a budget' },
  { id: 'comparison', label: 'Algorithm Comparison', group: 'Optimization', icon: GitCompareArrows, desc: 'Optimizers side by side' },
  { id: 'monte-carlo', label: 'Monte Carlo Simulation', group: 'Optimization', icon: Sigma, desc: 'Spread under uncertainty' },
  { id: 'campaigns', label: 'Campaigns', group: 'Management', icon: FolderKanban, desc: 'Saved plans and runs' },
  { id: 'reports', label: 'Reports', group: 'Management', icon: FileDown, desc: 'CSV exports' },
  { id: 'settings', label: 'Settings', group: 'Management', icon: SettingsIcon, desc: 'Account and display' },
];
const GROUPS: NavGroup[] = ['General', 'Intelligence', 'Optimization', 'Management'];

interface DashboardViewProps {
  user: UserResponse;
  onBackToLanding: () => void;
  onOpenAuth: () => void;
  onLogout: () => void;
}

export function DashboardView(props: DashboardViewProps) {
  return (
    <WorkspaceProvider>
      <Shell {...props} />
    </WorkspaceProvider>
  );
}

function readCollapsed(): boolean {
  try { return localStorage.getItem('graphiq_sidebar') === 'collapsed'; } catch { return false; }
}

function Shell({ user, onBackToLanding, onLogout }: DashboardViewProps) {
  const { route, navigate } = useHashRoute('overview');
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { setTaxonomy } = useWorkspace();

  const [pollTick, setPollTick] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setPollTick((n) => n + 1), 30_000);
    return () => clearInterval(t);
  }, []);
  const ready = useApi((signal) => getReadiness({ signal }), `ready-${pollTick}`);
  const health = useApi((signal) => getHealth({ signal }), 'health');
  const meta = useApi((signal) => getDatasetMetadata({ signal }), 'meta');
  const taxonomy = useApi((signal) => getTaxonomy({ signal }), 'taxonomy');
  useEffect(() => { if (taxonomy.data) setTaxonomy(taxonomy.data); }, [taxonomy.data, setTaxonomy]);

  const toggleCollapsed = () => setCollapsed((c) => {
    try { localStorage.setItem('graphiq_sidebar', c ? 'expanded' : 'collapsed'); } catch { /* storage unavailable */ }
    return !c;
  });
  const go: Navigate = (id, params) => { setMobileOpen(false); navigate(id, params); };
  const current = NAV.find((n) => n.id === route.id) ?? NAV[0];

  const engine = (() => {
    if (ready.error) return { label: 'API unreachable', tone: 'bg-danger' };
    const r = ready.data;
    if (!r) return { label: 'Checking backend…', tone: 'bg-faint' };
    if (r.ready) return { label: `Ready · Redis ${r.redis}`, tone: 'bg-success' };
    if (!r.graph_loaded) return { label: 'Graph not loaded', tone: 'bg-danger' };
    return { label: 'User store unavailable', tone: 'bg-warning' };
  })();

  return (
    <div className="min-h-screen bg-bg text-fg">
      {/* desktop sidebar */}
      <aside className={cx('fixed inset-y-0 left-0 z-40 hidden md:flex flex-col border-r border-line bg-sidebar transition-[width]',
        collapsed ? 'w-16' : 'w-60')}>
        <Brand collapsed={collapsed} onHome={onBackToLanding} />
        <SidebarNav active={route.id} collapsed={collapsed} onSelect={go} label="Main navigation" />
        <div className="mt-auto border-t border-line p-3">
          <div className={cx('flex items-center gap-2 text-xs text-muted', collapsed && 'justify-center')} data-testid="engine-status" title={engine.label}>
            <span className={cx('h-2 w-2 shrink-0 rounded-full', engine.tone)} aria-hidden="true" />
            <span className={cx('truncate', collapsed && 'sr-only')}>{engine.label}</span>
          </div>
          {!collapsed && meta.data && (
            <div className="mt-1.5 truncate text-[11px] text-faint" title={`Dataset ${meta.data.dataset_version}`}>
              {meta.data.synthetic ? 'Synthetic' : 'Real'} dataset v{meta.data.dataset_version} · {meta.data.validation_status}
            </div>
          )}
          <IconButton label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} icon={collapsed ? ChevronsRight : ChevronsLeft}
            onClick={toggleCollapsed} className={cx('mt-2', collapsed ? 'mx-auto flex' : '')} aria-expanded={!collapsed} />
        </div>
      </aside>

      {/* mobile navigation drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/60" aria-hidden="true" onClick={() => setMobileOpen(false)} />
          <div className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col border-r border-line bg-sidebar" role="dialog" aria-modal="true" aria-label="Navigation">
            <div className="flex items-center justify-between pr-2">
              <Brand collapsed={false} onHome={onBackToLanding} />
              <IconButton label="Close navigation" icon={X} onClick={() => setMobileOpen(false)} />
            </div>
            <SidebarNav active={route.id} collapsed={false} onSelect={go} label="Mobile navigation" />
          </div>
        </div>
      )}

      <div className={cx('transition-[padding]', collapsed ? 'md:pl-16' : 'md:pl-60')}>
        <TopBar current={current} onMenu={() => setMobileOpen(true)} onSearch={(q) => go('explorer', { q })}
          user={user} onLogout={onLogout} onSettings={() => go('settings')} engine={engine}
          datasetLabel={meta.data ? `${meta.data.synthetic ? 'Synthetic' : 'Real'} · v${meta.data.dataset_version.split('+')[0]}` : null} />
        <main className="mx-auto w-full max-w-[1500px] px-4 py-6 sm:px-6 lg:px-8">
          <Page id={route.id} params={route.params} navigate={go} />
          <footer className="mt-10 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4 text-xs text-faint">
            <span>GraphIQ · API {health.data ? `v${health.data.version}` : health.error ? 'unreachable' : '…'}</span>
            <span>Signed in as <span className="text-fg-2">{user.username}</span> ({user.role})</span>
          </footer>
        </main>
      </div>
    </div>
  );
}

function Page({ id, params, navigate }: { id: RouteId; params: URLSearchParams; navigate: Navigate }) {
  switch (id) {
    case 'overview': return <OverviewPage navigate={navigate} />;
    case 'topology': return <TopologyPage params={params} navigate={navigate} />;
    case 'explorer': return <ExplorerPage params={params} navigate={navigate} />;
    case 'analytics': return <NetworkAnalyticsPage navigate={navigate} />;
    case 'communities': return <CommunitiesPage navigate={navigate} />;
    case 'propagation': return <PropagationPage navigate={navigate} />;
    case 'relevance': return <NLPScorerView />;
    case 'optimizer': return <OptimizerEngineView onNavigateToCascade={() => navigate('monte-carlo')} onOpenCampaigns={() => navigate('campaigns')} />;
    case 'comparison': return <OverviewLedger onOpenMonteCarlo={() => navigate('monte-carlo')} />;
    case 'monte-carlo': return <MonteCarloPanel onOpenOptimizer={() => navigate('optimizer')} onOpenPropagation={() => navigate('propagation')} />;
    case 'campaigns': return <CampaignsView />;
    case 'reports': return <ReportsPage navigate={navigate} />;
    case 'settings': return <SettingsPage />;
  }
}

function Brand({ collapsed, onHome }: { collapsed: boolean; onHome: () => void }) {
  return (
    <button type="button" onClick={onHome} title="Back to the landing page" aria-label="GraphIQ home: back to the landing page"
      className={cx('flex h-14 items-center gap-2.5 px-4 text-left cursor-pointer', collapsed && 'justify-center px-0')}>
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/15 text-accent">
        <FlaskConical className="h-4 w-4" aria-hidden="true" />
      </span>
      {!collapsed && (
        <span className="flex flex-col leading-tight">
          <span className="text-sm font-semibold text-fg">GraphIQ</span>
          <span className="text-[11px] text-muted">Influencer intelligence</span>
        </span>
      )}
    </button>
  );
}

function SidebarNav({ active, collapsed, onSelect, label }: { active: RouteId; collapsed: boolean; onSelect: Navigate; label: string }) {
  return (
    <nav aria-label={label} className="flex-1 overflow-y-auto px-2 pb-3">
      {GROUPS.map((g) => (
        <div key={g} className="mt-3 first:mt-1">
          {collapsed ? <div className="mx-3 my-2 border-t border-line" aria-hidden="true" />
            : <div className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-faint">{g}</div>}
          <ul className="flex flex-col gap-0.5">
            {NAV.filter((n) => n.group === g).map((n) => {
              const on = n.id === active;
              const Icon = n.icon;
              return (
                <li key={n.id}>
                  <button type="button" onClick={() => onSelect(n.id)} aria-current={on ? 'page' : undefined}
                    aria-label={collapsed ? n.label : undefined} title={collapsed ? `${n.label} — ${n.desc}` : n.desc}
                    className={cx('relative flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm cursor-pointer',
                      collapsed && 'justify-center px-0',
                      on ? 'bg-elevated text-fg font-medium' : 'text-fg-2 hover:bg-elevated/60 hover:text-fg')}>
                    {on && <span className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-accent" aria-hidden="true" />}
                    <Icon className={cx('h-4 w-4 shrink-0', on ? 'text-accent' : 'text-muted')} aria-hidden="true" />
                    {!collapsed && <span className="truncate">{n.label}</span>}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function TopBar({ current, onMenu, onSearch, user, onLogout, onSettings, engine, datasetLabel }: {
  current: (typeof NAV)[number]; onMenu: () => void; onSearch: (q: string) => void; user: UserResponse;
  onLogout: () => void; onSettings: () => void; engine: { label: string; tone: string }; datasetLabel: string | null;
}) {
  const [q, setQ] = useState('');
  const { currency, setCurrency, inrPerUsd } = useWorkspace();
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur sm:px-6 lg:px-8">
      <IconButton label="Open navigation" icon={Menu} onClick={onMenu} className="md:hidden" />
      <nav aria-label="Breadcrumb" className="hidden min-w-0 sm:block">
        <ol className="flex items-center gap-1.5 text-sm">
          <li className="text-muted">{current.group}</li>
          <li aria-hidden="true" className="text-faint">/</li>
          <li aria-current="page" className="truncate font-medium text-fg">{current.label}</li>
        </ol>
      </nav>
      <form role="search" className="ml-auto flex w-full max-w-sm items-center" onSubmit={(e) => { e.preventDefault(); if (q.trim()) { onSearch(q.trim()); setQ(''); } }}>
        <label htmlFor="global-search" className="sr-only">Search influencers by name or ID</label>
        <div className="relative w-full">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" aria-hidden="true" />
          <input id="global-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search influencers…" maxLength={100}
            className="h-9 w-full rounded-lg border border-line bg-card pl-8 pr-3 text-sm text-fg placeholder:text-faint focus:border-accent focus:outline-none" />
        </div>
      </form>
      {datasetLabel && (
        <span className="hidden items-center gap-1.5 rounded-lg border border-line px-2.5 py-1 text-xs text-muted lg:inline-flex" title={`${engine.label}. One dataset is loaded on this server, so there is nothing to switch.`}>
          <span className={cx('h-1.5 w-1.5 rounded-full', engine.tone)} aria-hidden="true" />{datasetLabel}
        </span>
      )}
      {inrPerUsd !== null && (
        <div className="hidden items-center rounded-lg border border-line p-0.5 text-xs sm:flex" role="group" aria-label="Display currency">
          {(['INR', 'USD'] as const).map((c) => (
            <button key={c} type="button" onClick={() => setCurrency(c)} aria-pressed={currency === c}
              aria-label={c === 'INR' ? 'Show amounts in Indian rupees' : 'Show amounts in US dollars'}
              className={cx('rounded-md px-2 py-1 cursor-pointer', currency === c ? 'bg-elevated text-fg' : 'text-muted')}>{c === 'INR' ? '₹' : '$'}</button>
          ))}
        </div>
      )}
      <UserMenu user={user} onLogout={onLogout} onSettings={onSettings} />
    </header>
  );
}

function UserMenu({ user, onLogout, onSettings }: { user: UserResponse; onLogout: () => void; onSettings: () => void }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onDoc);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('mousedown', onDoc); document.removeEventListener('keydown', onKey); };
  }, [open]);
  const initials = user.username.slice(0, 2).toUpperCase();
  return (
    <div className="relative" ref={box}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open} aria-label={`Account menu for ${user.username}`}
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-line bg-elevated text-xs font-semibold text-fg cursor-pointer">
        {initials}
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-11 z-50 w-56 rounded-xl border border-line bg-elevated p-1.5 shadow-2xl">
          <div className="px-2.5 py-2">
            <div className="truncate text-sm font-medium text-fg">{user.username}</div>
            <div className="truncate text-xs text-muted">{user.email ?? 'no e-mail on file'} · {user.role}</div>
          </div>
          <div className="my-1 border-t border-line" />
          <button type="button" role="menuitem" onClick={() => { setOpen(false); onSettings(); }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-fg-2 hover:bg-card hover:text-fg cursor-pointer">
            <SettingsIcon className="h-4 w-4" aria-hidden="true" />Settings
          </button>
          <button type="button" role="menuitem" onClick={() => { setOpen(false); onLogout(); }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-fg-2 hover:bg-card hover:text-fg cursor-pointer">
            <LogOut className="h-4 w-4" aria-hidden="true" />Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export default DashboardView;
