/**
 * GraphIQ frontend redesign: application shell, every page's backend wiring,
 * dialogs, toasts and the source rules (no alert, no casts, no fabricated
 * claims). Mocked bodies are real backend captures (tests/fixtures/api).
 */
import { describe, expect, it, vi } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { useEffect, useState } from 'react';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DashboardView, NAV } from '../app/components/DashboardView';
import { ExplorerPage } from '../app/components/pages/ExplorerPage';
import { NetworkAnalyticsPage } from '../app/components/pages/NetworkAnalyticsPage';
import { CommunitiesPage } from '../app/components/pages/CommunitiesPage';
import { PropagationPage } from '../app/components/pages/PropagationPage';
import { ReportsPage } from '../app/components/pages/ReportsPage';
import { SettingsPage } from '../app/components/pages/SettingsPage';
import { CampaignsView } from '../app/components/CampaignsView';
import { ComparisonTable } from '../app/components/optimization/ComparisonTable';
import { Dialog } from '../app/components/ui/Dialog';
import { ToastProvider, useToast } from '../app/components/ui/Toast';
import { WorkspaceProvider, useWorkspace } from '../app/lib/workspace';
import { toCsv } from '../app/lib/csv';
import { baseRoutes, fixture, mockApi } from './mockApi';
import type { CompareResponse, DashboardResponse, GraphStatsResponse, OptimizationResponse, RankingResponse, TaxonomyResponse, UserResponse } from '../app/lib/api';

const user = fixture<UserResponse>('me');
const opt = fixture<OptimizationResponse>('optimize_celf');
const dash = fixture<DashboardResponse>('dashboard');
const fmt = (n: number) => n.toLocaleString('en-IN');
const nav = () => within(screen.getByRole('navigation', { name: 'Main navigation' }));
const go = (name: RegExp) => userEvent.click(nav().getByRole('button', { name }));

function WithTaxonomy({ children }: { children: React.ReactNode }) {
  const { setTaxonomy } = useWorkspace();
  useEffect(() => { setTaxonomy(fixture<TaxonomyResponse>('niches')); }, [setTaxonomy]);
  return <>{children}</>;
}
const wrap = (ui: React.ReactNode) => render(<ToastProvider><WorkspaceProvider inrPerUsd={null}><WithTaxonomy>{ui}</WithTaxonomy></WorkspaceProvider></ToastProvider>);
const renderApp = () => render(<ToastProvider><DashboardView user={user} onBackToLanding={() => {}} onOpenAuth={() => {}} onLogout={() => {}} /></ToastProvider>);
const params = (q = '') => new URLSearchParams(q);
const noop = () => {};
const readBlob = (b: Blob) => new Promise<string>((res) => { const r = new FileReader(); r.onload = () => res(String(r.result)); r.readAsText(b); });

// ── shell ────────────────────────────────────────────────────────────────
describe('application shell', () => {
  it('groups 13 destinations under General, Intelligence, Optimization and Management, one entry each', async () => {
    mockApi(baseRoutes());
    renderApp();
    const labels = NAV.map((n) => n.label);
    expect(new Set(labels).size).toBe(13);
    expect(labels).toEqual(['Overview', 'Network Topology', 'Influencer Explorer', 'Network Analytics', 'Community Detection',
      'Influence Propagation', 'Campaign Relevance', 'Budget Optimizer', 'Algorithm Comparison', 'Monte Carlo Simulation', 'Campaigns', 'Reports', 'Settings']);
    for (const g of ['General', 'Intelligence', 'Optimization', 'Management']) expect(nav().getByText(g)).toBeTruthy();
    expect(nav().getAllByRole('button')).toHaveLength(13);
    expect(nav().getByRole('button', { name: /^Overview/ }).getAttribute('aria-current')).toBe('page');
    const crumb = screen.getByRole('navigation', { name: 'Breadcrumb' });
    expect(crumb.textContent).toMatch(/General\/Overview/);
    await go(/Network Analytics/);
    expect(window.location.hash).toBe('#/analytics');
    expect(crumb.textContent).toMatch(/Intelligence\/Network Analytics/);
    expect(nav().getByRole('button', { name: /^Overview/ }).getAttribute('aria-current')).toBeNull();
  });

  it('collapses the sidebar to icons with tooltips and remembers it', async () => {
    mockApi(baseRoutes());
    renderApp();
    await userEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }));
    const item = nav().getByRole('button', { name: 'Budget Optimizer' });
    expect(item.getAttribute('title')).toMatch(/Budget Optimizer — Best creators/);
    expect(item.textContent).toBe('');
    expect(localStorage.getItem('graphiq_sidebar')).toBe('collapsed');
    await userEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }));
    expect(nav().getByRole('button', { name: /Budget Optimizer/ }).textContent).toMatch('Budget Optimizer');
  });

  it('opens a route from the URL hash and follows hash changes (deep links, back button)', async () => {
    mockApi({ ...baseRoutes(), 'GET /api/v1/analytics': { body: fixture('communities_all') } });
    window.location.hash = '#/reports';
    renderApp();
    expect(await screen.findByRole('heading', { name: 'Reports', level: 1 })).toBeTruthy();
    act(() => { window.location.hash = '#/settings'; window.dispatchEvent(new HashChangeEvent('hashchange')); });
    expect(await screen.findByRole('heading', { name: 'Settings', level: 1 })).toBeTruthy();
  });

  it('global search opens the Influencer Explorer with the query sent to the backend', async () => {
    const api = mockApi({ ...baseRoutes(), 'GET /api/v1/analytics/communities': { body: fixture('communities_all') },
      'GET /api/v1/analytics/rankings': { body: fixture('rankings_search') } });
    renderApp();
    await userEvent.type(screen.getByLabelText('Search influencers by name or ID'), 'user_10{enter}');
    expect(window.location.hash).toBe('#/explorer?q=user_10');
    await waitFor(() => expect(api.callsTo('GET', '/api/v1/analytics/rankings').some((c) => c.query.get('search') === 'user_10')).toBe(true));
    expect((screen.getByLabelText('Search creators by ID or name') as HTMLInputElement).value).toBe('user_10');
  });

  it('user menu shows the account and offers Settings and Sign out', async () => {
    mockApi(baseRoutes());
    const onLogout = vi.fn();
    render(<ToastProvider><DashboardView user={user} onBackToLanding={noop} onOpenAuth={noop} onLogout={onLogout} /></ToastProvider>);
    const btn = screen.getByRole('button', { name: `Account menu for ${user.username}` });
    await userEvent.click(btn);
    expect(btn.getAttribute('aria-expanded')).toBe('true');
    const menu = screen.getByRole('menu');
    expect(menu.textContent).toMatch(user.username);
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('menu')).toBeNull();
    await userEvent.click(btn);
    await userEvent.click(screen.getByRole('menuitem', { name: 'Sign out' }));
    expect(onLogout).toHaveBeenCalledTimes(1);
  });

  it('shows no notifications bell and no currency toggle when nothing backs them', () => {
    mockApi(baseRoutes());
    renderApp();
    expect(screen.queryByRole('button', { name: /notification/i })).toBeNull();
    expect(screen.queryByRole('group', { name: 'Display currency' })).toBeNull();
  });
});

// ── overview ─────────────────────────────────────────────────────────────
describe('overview', () => {
  it('KPIs come from the summary and graph stats; quick actions navigate', async () => {
    mockApi({ ...baseRoutes(), 'GET /api/v1/graph/stats': { body: fixture('graph_stats') } });
    renderApp();
    expect(within(await screen.findByTestId('kpi-creators')).getByText(fmt(dash.network.num_nodes))).toBeTruthy();
    expect(within(screen.getByTestId('kpi-edges')).getByText(fmt(dash.network.num_edges))).toBeTruthy();
    expect(within(screen.getByTestId('kpi-communities')).getByText(String(dash.communities.count))).toBeTruthy();
    const stats = fixture<GraphStatsResponse>('graph_stats');
    expect(await screen.findByText(stats.in_degree.mean.toFixed(2))).toBeTruthy();
    const ids = within(screen.getByTestId('top-influencers')).getAllByRole('button').map((b) => b.textContent);
    expect(ids).toEqual(dash.top_influencers.map((t) => t.influencer_id));
    expect(screen.queryByText(/%\s*(vs|since)/i)).toBeNull(); // no invented period changes
    const quick = within(screen.getByRole('region', { name: 'Quick actions' }));
    for (const [label, hash] of [['Explore network', '#/topology'], ['Find influencers', '#/explorer'], ['Run optimization', '#/optimizer'],
      ['Compare algorithms', '#/comparison'], ['Analyze communities', '#/communities']] as const) {
      expect(quick.getByRole('button', { name: label })).toBeTruthy();
      void hash;
    }
    await userEvent.click(quick.getByRole('button', { name: 'Analyze communities' }));
    expect(window.location.hash).toBe('#/communities');
  });
});

// ── explorer ─────────────────────────────────────────────────────────────
describe('influencer explorer', () => {
  const rankings = fixture<RankingResponse>('rankings_ui');
  const routes = () => ({
    'GET /api/v1/analytics/communities': { body: fixture('communities_all') },
    'GET /api/v1/analytics/rankings': ({ query }: { query: URLSearchParams }) => ({ body: query.get('min_cost') ? fixture('rankings_cost') : rankings }),
    'GET /api/v1/analytics/nodes/': { body: fixture('node_details') },
    'GET /api/v1/graph/neighbors/': { body: fixture('neighbors_user_3153') },
  });
  const last = (api: ReturnType<typeof mockApi>) => api.callsTo('GET', '/api/v1/analytics/rankings').at(-1)!.query;

  it('sends cost and influence-score filters to the backend and validates the range', async () => {
    const api = mockApi(routes());
    wrap(<ExplorerPage params={params()} navigate={noop} />);
    await screen.findByTestId('rankings-table');
    await userEvent.type(screen.getByLabelText('Min cost (INR)'), '2000');
    await userEvent.type(screen.getByLabelText('Max cost (INR)'), '6000');
    await userEvent.selectOptions(screen.getByLabelText('Minimum influence score'), '0.1');
    await waitFor(() => expect(last(api).get('max_cost')).toBe('6000'));
    expect(last(api).get('min_cost')).toBe('2000');
    expect(last(api).get('min_influence_score')).toBe('0.1');
    await waitFor(() => expect(screen.getByTestId('rankings-total').textContent).toMatch('31 creators'));
    const calls = api.callsTo('GET', '/api/v1/analytics/rankings').length;
    await userEvent.clear(screen.getByLabelText('Min cost (INR)'));
    await userEvent.type(screen.getByLabelText('Min cost (INR)'), '9000');
    expect(await screen.findByText('Minimum cost is above the maximum.')).toBeTruthy();
    await new Promise((r) => setTimeout(r, 500));
    expect(api.callsTo('GET', '/api/v1/analytics/rankings').length).toBe(calls);
  });

  it('selects rows across the page, exports them and hands them to Propagation as seeds', async () => {
    mockApi(routes());
    const navigate = vi.fn();
    const created: Blob[] = [];
    vi.spyOn(URL, 'createObjectURL').mockImplementation((b) => { created.push(b as Blob); return 'blob:x'; });
    wrap(<ExplorerPage params={params()} navigate={navigate} />);
    await screen.findByTestId('rankings-table');
    const [a, b] = rankings.items;
    await userEvent.click(screen.getByLabelText(`Select ${a.influencer_id}`));
    await userEvent.click(screen.getByLabelText(`Select ${b.influencer_id}`));
    const bar = screen.getByTestId('selection-bar');
    expect(bar.textContent).toMatch('2 selected');
    await userEvent.click(within(bar).getByRole('button', { name: /Export selected/ }));
    const csv = await readBlob(created[0]);
    expect(csv.split('\n')).toHaveLength(3);
    expect(csv).toMatch(a.influencer_id);
    await userEvent.click(within(bar).getByRole('button', { name: /Simulate as seed set/ }));
    expect(navigate).toHaveBeenCalledWith('propagation', { seeds: `${a.influencer_id},${b.influencer_id}` });
    await userEvent.click(screen.getByLabelText('Select all creators on this page'));
    expect(screen.getByTestId('selection-bar').textContent).toMatch(`${rankings.items.length} selected`);
  });

  it('opens a profile drawer with metrics and connected influencers from the backend', async () => {
    const api = mockApi(routes());
    wrap(<ExplorerPage params={params()} navigate={noop} />);
    await screen.findByTestId('rankings-table');
    await userEvent.click(screen.getByRole('button', { name: `Details for ${rankings.items[0].influencer_id}` }));
    const drawer = await screen.findByTestId('creator-details');
    await within(drawer).findByText('Degree centrality');
    const nb = fixture<{ outgoing: { total: number; items: { neighbor: { influencer_id: string } }[] } }>('neighbors_user_3153');
    expect(await within(drawer).findByText(nb.outgoing.items[0].neighbor.influencer_id)).toBeTruthy();
    expect(api.callsTo('GET', '/api/v1/graph/neighbors/')[0].query.get('direction')).toBe('out');
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByTestId('creator-details')).toBeNull();
  });

  it('reads community and query from the URL', async () => {
    const api = mockApi(routes());
    wrap(<ExplorerPage params={params('q=user_1&community=3')} navigate={noop} />);
    await waitFor(() => expect(last(api).get('community_id')).toBe('3'));
    await waitFor(() => expect(last(api).get('search')).toBe('user_1'));
  });
});

// ── network analytics ────────────────────────────────────────────────────
describe('network analytics', () => {
  it('shows backend statistics, the backend histogram bins, centrality rankings and honest gaps', async () => {
    const stats = fixture<GraphStatsResponse>('graph_stats');
    const api = mockApi({
      'GET /api/v1/graph/stats': { body: stats },
      'GET /api/v1/analytics/summary': { body: fixture('analytics_summary') },
      'GET /api/v1/analytics/rankings': { body: fixture('rankings_ui') },
    });
    wrap(<NetworkAnalyticsPage navigate={noop} />);
    const kpis = await screen.findByTestId('network-stats');
    expect(within(kpis).getByText(fmt(stats.num_nodes))).toBeTruthy();
    const hist = screen.getByRole('img', { name: 'In-degree histogram' });
    expect(hist.querySelectorAll('li')).toHaveLength(Object.keys(stats.in_degree.histogram).length);
    await userEvent.click(screen.getByRole('tab', { name: 'Out-degree' }));
    expect(screen.getByRole('img', { name: 'Out-degree histogram' }).textContent).toMatch('20+');
    await userEvent.click(screen.getByRole('tab', { name: 'Betweenness' }));
    await waitFor(() => expect(api.callsTo('GET', '/api/v1/analytics/rankings').some((c) => c.query.get('rank_by') === 'betweenness')).toBe(true));
    expect(screen.getAllByTestId('unavailable').map((u) => u.textContent).join(' ')).toMatch(/clustering coefficient.*Diameter/s);
    expect(await screen.findByText(/Louvain, resolution 1, seed 42/)).toBeTruthy();
  });
});

// ── communities ──────────────────────────────────────────────────────────
describe('community detection', () => {
  it('names the algorithm from the backend and links a community to the topology and explorer', async () => {
    const navigate = vi.fn();
    mockApi({
      'GET /api/v1/analytics/communities/': { body: fixture('community_detail') },
      'GET /api/v1/analytics/communities': { body: fixture('communities_all') },
      'GET /api/v1/analytics/summary': { body: fixture('analytics_summary') },
      'GET /api/v1/analytics/rankings': { body: fixture('community_members') },
    });
    wrap(<CommunitiesPage navigate={navigate} />);
    expect(await screen.findByText(/Louvain communities \(resolution 1, weighted by edge probability, seed 42\)/)).toBeTruthy();
    const detail = await screen.findByTestId('community-detail');
    await userEvent.click(within(detail).getByRole('button', { name: /Highlight in Network Topology/ }));
    expect(navigate).toHaveBeenCalledWith('topology', { community: 0 });
    await userEvent.click(within(detail).getByRole('button', { name: /Explore members/ }));
    expect(navigate).toHaveBeenCalledWith('explorer', { community: 0 });
    await userEvent.selectOptions(screen.getByLabelText('Min size'), '100');
    const rows = within(screen.getByTestId('community-list')).getAllByRole('row').slice(1);
    const all = fixture<{ items: { size: number }[] }>('communities_all');
    expect(rows).toHaveLength(all.items.filter((c) => c.size >= 100).length);
  });
});

// ── propagation ──────────────────────────────────────────────────────────
describe('influence propagation', () => {
  const routes = () => ({
    'GET /api/v1/engine/info': { body: fixture('engine_info') },
    'POST /api/v1/evaluate/monte-carlo': { body: fixture('monte_carlo_two') },
    'POST /api/v1/evaluate/marginal-gain': { body: fixture('marginal_gain') },
    'GET /api/v1/graph/ego/': { body: fixture('ego_out_user_3153') },
    'GET /api/v1/analytics/rankings': { body: fixture('rankings_search') },
  });

  it('simulates exactly the seeds from the URL and shows the backend statistics', async () => {
    const api = mockApi(routes());
    window.location.hash = '#/propagation?seeds=user_3153,user_618';
    wrap(<PropagationPage navigate={noop} />);
    expect(within(screen.getByTestId('seed-list')).getAllByRole('listitem')).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: /Run simulation/ }));
    const res = await screen.findByTestId('propagation-result');
    const mc = fixture<{ expected_spread: number; simulation_count: number }>('monte_carlo_two');
    expect(await within(res).findByText(mc.expected_spread.toFixed(2))).toBeTruthy();
    expect(api.callsTo('POST', '/api/v1/evaluate/monte-carlo')[0].body).toEqual({ seed_ids: ['user_3153', 'user_618'], num_simulations: 200, random_seed: 2026 });
    expect(within(res).getByText(/Monte Carlo estimate from 200 cascades/)).toBeTruthy();
    // the one-hop exposure graph is labelled as structure, not a simulated trace
    expect(screen.getByText(/not a simulated activation trace/)).toBeTruthy();
    await waitFor(() => expect(api.callsTo('GET', '/api/v1/graph/ego/').every((c) => c.query.get('direction') === 'out')).toBe(true));
    expect(screen.getAllByTestId('unavailable')).toHaveLength(3);
  });

  it('validates before simulating and estimates a marginal gain', async () => {
    const api = mockApi(routes());
    window.location.hash = '#/propagation';
    wrap(<PropagationPage navigate={noop} />);
    await userEvent.click(screen.getByRole('button', { name: /Run simulation/ }));
    expect(await screen.findByText('Add at least one seed creator.')).toBeTruthy();
    expect(api.callsTo('POST', '/api/v1/evaluate/monte-carlo')).toHaveLength(0);
    await userEvent.type(screen.getByLabelText('Add a creator'), 'user_10');
    await userEvent.click(await screen.findByRole('option', { name: /user_1045/ }));
    await userEvent.clear(screen.getByLabelText('Simulations'));
    await userEvent.type(screen.getByLabelText('Simulations'), '5');
    await userEvent.click(screen.getByRole('button', { name: /Run simulation/ }));
    expect(await screen.findByText(/Simulations must be a whole number from 10 to 500/)).toBeTruthy();
    await userEvent.clear(screen.getByLabelText('Simulations'));
    await userEvent.type(screen.getByLabelText('Simulations'), '200');
    await userEvent.type(screen.getByLabelText('Candidate creator ID'), 'user_4120');
    await userEvent.click(screen.getByRole('button', { name: /Estimate marginal gain/ }));
    const mg = await screen.findByTestId('marginal-gain');
    expect(within(mg).getByText('+5.17')).toBeTruthy();
    expect(api.callsTo('POST', '/api/v1/evaluate/marginal-gain')[0].body).toMatchObject({ seed_ids: ['user_1045'], candidate_id: 'user_4120', num_simulations: 200 });
  });
});

// ── comparison ───────────────────────────────────────────────────────────
describe('algorithm comparison', () => {
  it('sends only the chosen algorithms, requires two, and charts the result with overlaps', async () => {
    const created = fixture('job_created');
    const completed = { ...fixture<Record<string, unknown>>('job_completed'), result: fixture('compare') };
    const api = mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/compare/jobs': { status: 202, body: created }, 'GET /api/v1/jobs/': { body: completed } });
    renderApp();
    await go(/Algorithm Comparison/);
    const setup = screen.getByRole('region', { name: 'Comparison setup' });
    for (const n of ['BLII', 'Greedy (budgeted best-of)', 'Community-aware optimizer', 'Heuristic Pre-filter + CELF', 'Growth and Recency Heuristic', 'CELF++']) {
      await userEvent.click(within(setup).getByLabelText(new RegExp(`^${n.replace(/[()+]/g, '\\$&')}`)));
    }
    await userEvent.click(within(setup).getByRole('button', { name: /compare all models/i }));
    expect(await within(setup).findByText('Choose at least two algorithms to compare.')).toBeTruthy();
    await userEvent.click(within(setup).getByLabelText(/^CELF\+\+/));
    await userEvent.click(within(setup).getByRole('button', { name: /compare all models/i }));
    await waitFor(() => expect(api.callsTo('POST', '/api/v1/optimize/compare/jobs')).toHaveLength(1));
    expect((api.callsTo('POST', '/api/v1/optimize/compare/jobs')[0].body as { algorithms: string[] }).algorithms).toEqual(['celf', 'celf_pp']);
    const charts = await screen.findByTestId('comparison-charts', {}, { timeout: 5000 });
    expect(await within(charts).findByRole('img', { name: 'Total cost against expected spread per algorithm' })).toBeTruthy();
    const matrix = within(charts).getByTestId('overlap-matrix');
    expect(within(matrix).getAllByText('100%').length).toBeGreaterThanOrEqual(7);
  });

  it('lists a failed optimizer separately', () => {
    const cmp = fixture<CompareResponse>('compare_partial');
    render(<ComparisonTable cmp={cmp} currency="INR" />);
    expect(screen.getByTestId('comparison-failures').textContent).toMatch(/One optimizer failed.*BLII/s);
  });
});

// ── optimizer ────────────────────────────────────────────────────────────
describe('budget optimizer', () => {
  it('labels heuristics honestly and does not offer GraphSAGE or Temporal GNN as models', async () => {
    mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf': { body: opt } });
    renderApp();
    await go(/Budget Optimizer/);
    const select = screen.getByLabelText(/^Algorithm/) as HTMLSelectElement;
    const opts = [...select.options].map((o) => o.textContent);
    expect(opts.join(' ')).not.toMatch(/GraphSAGE|Temporal|GNN|LSTM/);
    expect(within(select).getByRole('group', { name: 'Heuristic (no guarantee)' })).toBeTruthy();
    expect(screen.getByText(/GraphSAGE and Temporal GNN-LSTM optimizers are not implemented/)).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: /run optimization/i }));
    await screen.findByTestId('optimizer-summary');
    expect(screen.getByRole('img', { name: 'Budget allocation across selected creators' })).toBeTruthy();
    expect(screen.getByRole('img', { name: 'Marginal gain per selected influencer' }).querySelectorAll('li')).toHaveLength(opt.selected_influencers.length);
  });
});

// ── reports, settings ────────────────────────────────────────────────────
describe('reports', () => {
  it('builds CSV files from API responses only and disables reports with no data yet', async () => {
    const created: Blob[] = [];
    vi.spyOn(URL, 'createObjectURL').mockImplementation((b) => { created.push(b as Blob); return 'blob:x'; });
    const stats = fixture<GraphStatsResponse>('graph_stats');
    mockApi({ 'GET /api/v1/graph/stats': { body: stats }, 'GET /api/v1/analytics/communities': { body: fixture('communities_all') } });
    wrap(<ReportsPage navigate={noop} />);
    expect((screen.getByRole('button', { name: 'Download Latest optimization report as CSV' }) as HTMLButtonElement).disabled).toBe(true);
    await userEvent.click(screen.getByRole('button', { name: 'Download Network analytics report as CSV' }));
    await waitFor(() => expect(created).toHaveLength(1));
    const csv = await readBlob(created[0]);
    expect(csv).toMatch(`nodes,,${stats.num_nodes}`);
    expect(csv).toMatch(`in_degree_histogram,0,${stats.in_degree.histogram['0']}`);
    expect(await within(screen.getByTestId('toasts')).findByText(/Network analytics report downloaded/)).toBeTruthy();
    expect(screen.getByTestId('unavailable').textContent).toMatch('PDF export');
  });

  it('escapes CSV values', () => {
    expect(toCsv(['a', 'b'], [['x,y', 'say "hi"'], [null, 3]])).toBe('a,b\n"x,y","say ""hi"""\n,3');
  });
});

describe('settings', () => {
  it('shows the account, dataset and engine, and lets an admin disable a user after confirmation', async () => {
    const admin = { ...user, username: 'admin', role: 'admin' };
    const users = fixture<{ items: { username: string; disabled: boolean }[] }>('admin_users');
    const other = users.items.find((u) => u.username !== 'admin')!;
    const api = mockApi({
      'GET /api/auth/me': { body: admin }, 'GET /health': { body: fixture('health') },
      'GET /api/v1/dataset/metadata': { body: fixture('metadata') }, 'GET /api/v1/engine/info': { body: fixture('engine_info') },
      'GET /api/admin/users': { body: users },
      [`POST /api/admin/users/${other.username}/disable`]: { body: { ...other, disabled: true } },
    });
    wrap(<SettingsPage />);
    const table = await screen.findByTestId('admin-users');
    await userEvent.click(within(table).getByRole('button', { name: 'Disable' }));
    const dialog = screen.getByRole('dialog', { name: `Disable ${other.username}?` });
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(api.callsTo('POST', '/api/admin/users')).toHaveLength(0);
    await userEvent.click(within(table).getByRole('button', { name: 'Disable' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Disable account' }));
    await waitFor(() => expect(api.callsTo('POST', `/api/admin/users/${other.username}/disable`)).toHaveLength(1));
    expect(await within(screen.getByTestId('toasts')).findByText(`${other.username} is now disabled.`)).toBeTruthy();
    expect(screen.getByText(/independent cascade/)).toBeTruthy();
  });

  it('hides user administration from non-admins', async () => {
    const member = { ...user, username: 'pat', role: 'user' };
    mockApi({ 'GET /api/auth/me': { body: member }, 'GET /health': { body: fixture('health') },
      'GET /api/v1/dataset/metadata': { body: fixture('metadata') }, 'GET /api/v1/engine/info': { body: fixture('engine_info') } });
    wrap(<SettingsPage />);
    expect(await screen.findByText('pat')).toBeTruthy();
    expect(screen.queryByTestId('admin-users')).toBeNull();
  });
});

// ── campaigns ────────────────────────────────────────────────────────────
describe('campaigns', () => {
  const detail = fixture<{ campaign_id: string; name: string }>('campaign_detail');
  const cid = detail.campaign_id;
  const routes = () => ({
    'GET /api/v1/campaigns': ({ path: p }: { path: string }) => (p === '/api/v1/campaigns' ? { body: fixture('campaign_list') } : { body: detail }),
    [`GET /api/v1/campaigns/${cid}/runs`]: { body: fixture('campaign_runs') },
    [`PATCH /api/v1/campaigns/${cid}`]: ({ body }: { body: unknown }) => ({ body: { ...detail, ...(body as object) } }),
    [`DELETE /api/v1/campaigns/${cid}`]: { body: { campaign_id: cid, deleted: true } },
  });

  it('edits details through a validated dialog', async () => {
    const api = mockApi(routes());
    wrap(<CampaignsView />);
    await screen.findByTestId('campaign-panel');
    await userEvent.click(screen.getByRole('button', { name: 'Edit' }));
    const dialog = screen.getByRole('dialog', { name: 'Edit campaign' });
    await userEvent.clear(within(dialog).getByLabelText('Name'));
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save changes' }));
    expect(await within(dialog).findByText(/Name is required/)).toBeTruthy();
    await userEvent.type(within(dialog).getByLabelText('Name'), 'Renamed launch');
    await userEvent.type(within(dialog).getByLabelText('Max influencers'), '12');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save changes' }));
    await waitFor(() => expect(api.callsTo('PATCH', `/api/v1/campaigns/${cid}`)).toHaveLength(1));
    expect(api.callsTo('PATCH', `/api/v1/campaigns/${cid}`)[0].body).toMatchObject({ name: 'Renamed launch', max_seeds: 12, industry_filter: 'FinTech', keywords: ['payments', 'upi'] });
    expect(await within(screen.getByTestId('toasts')).findByText(/Renamed launch.*updated/)).toBeTruthy();
  });

  it('asks before deleting; Escape deletes nothing', async () => {
    const api = mockApi(routes());
    wrap(<CampaignsView />);
    await screen.findByTestId('campaign-panel');
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await userEvent.keyboard('{Escape}');
    expect(api.callsTo('DELETE', '/api/v1/campaigns')).toHaveLength(0);
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete campaign' }));
    await waitFor(() => expect(api.callsTo('DELETE', `/api/v1/campaigns/${cid}`)).toHaveLength(1));
  });
});

// ── primitives ───────────────────────────────────────────────────────────
describe('dialog and toasts', () => {
  function Harness({ busy = false }: { busy?: boolean }) {
    const [open, setOpen] = useState(false);
    return (
      <>
        <button type="button" onClick={() => setOpen(true)}>Open</button>
        <Dialog open={open} onClose={() => setOpen(false)} title="Example" busy={busy}><input aria-label="Field" /></Dialog>
      </>
    );
  }
  it('dialog is modal, traps focus, closes on Escape and backdrop unless busy, and restores focus', async () => {
    render(<Harness />);
    const opener = screen.getByRole('button', { name: 'Open' });
    await userEvent.click(opener);
    const dialog = screen.getByRole('dialog', { name: 'Example' });
    expect(dialog.getAttribute('aria-modal')).toBe('true');
    for (let i = 0; i < 4; i++) { await userEvent.tab(); expect(dialog.contains(document.activeElement)).toBe(true); }
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(opener);
    await userEvent.click(opener);
    fireEvent.click(screen.getByTestId('dialog-backdrop'));
    expect(screen.queryByRole('dialog')).toBeNull();
  });
  it('a busy dialog cannot be dismissed', async () => {
    render(<Harness busy />);
    await userEvent.click(screen.getByRole('button', { name: 'Open' }));
    await userEvent.keyboard('{Escape}');
    expect(screen.getByRole('dialog')).toBeTruthy();
  });
  it('toasts announce success as status and errors as alert, dismiss on request and by themselves', async () => {
    function Fire() {
      const t = useToast();
      return <><button type="button" onClick={() => t.success('Saved.')}>ok</button><button type="button" onClick={() => t.error('Failed.')}>bad</button></>;
    }
    render(<ToastProvider><Fire /></ToastProvider>);
    await userEvent.click(screen.getByRole('button', { name: 'ok' }));
    await userEvent.click(screen.getByRole('button', { name: 'bad' }));
    const box = screen.getByTestId('toasts');
    expect(within(box).getByRole('status').textContent).toMatch('Saved.');
    expect(within(box).getByRole('alert').textContent).toMatch('Failed.');
    await userEvent.click(within(box).getAllByRole('button', { name: 'Dismiss notification' })[0]);
    expect(within(box).queryByText('Saved.')).toBeNull();
    vi.useFakeTimers();
    fireEvent.click(screen.getByRole('button', { name: 'ok' }));
    act(() => { vi.advanceTimersByTime(6000); });
    expect(within(box).queryByText('Saved.')).toBeNull();
  });
});

// ── source rules ─────────────────────────────────────────────────────────
describe('source rules', () => {
  const files: string[] = [];
  const walk = (d: string) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p); else if (/\.tsx?$/.test(e.name) && !e.name.startsWith('api-schema')) files.push(p);
  });
  walk(path.resolve(__dirname, '../app'));
  const text = () => files.map((f) => fs.readFileSync(f, 'utf8')).join('\n');

  it('never uses alert(), confirm() or prompt()', () => {
    expect(files.filter((f) => /\b(window\.)?(alert|confirm|prompt)\(/.test(fs.readFileSync(f, 'utf8')))).toEqual([]);
  });
  it('does not cast API data to hide type mismatches', () => {
    const allowed = ['ForceGraphCanvas.tsx', 'validate.ts'];
    expect(files.filter((f) => !allowed.some((a) => f.endsWith(a)) && /as unknown as|as any\b|as Record<string/.test(fs.readFileSync(f, 'utf8')))).toEqual([]);
  });
  it('uses no random metrics, sample data or invented claims', () => {
    const t = text();
    expect(t).not.toMatch(/Math\.random\(/);
    expect(t).not.toMatch(/elena_arch|Latency: <strong|gRPC|View 3D Corridor|3D Warp|99\.4%|5\.84×/);
  });
  it('app colours come from the design tokens (no legacy palette left)', () => {
    expect(text()).not.toMatch(/#f3db7a|#faf6ee|#3e2c25|font-cinzel text-xl/i);
  });
});

// ── deep links ───────────────────────────────────────────────────────────
describe('reload inside the app', () => {
  it('reopens the hashed page after the stored session is verified, not the landing page', async () => {
    const { default: Page } = await import('../app/page');
    mockApi({ ...baseRoutes(), 'GET /api/v1/analytics/communities': { body: fixture('communities_all') } });
    localStorage.setItem('graphiq_token', 'test-token');
    window.location.hash = '#/reports';
    render(<Page />);
    expect(await screen.findByRole('heading', { name: 'Reports', level: 1 })).toBeTruthy();
  });
});
