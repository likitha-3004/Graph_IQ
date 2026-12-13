import { describe, expect, it } from 'vitest';
import { render, screen, waitFor, within, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DashboardView } from '../app/components/DashboardView';
import { ToastProvider } from '../app/components/ui/Toast';
import { baseRoutes, fixture, mockApi } from './mockApi';
import type { OptimizationResponse, UserResponse } from '../app/lib/api';

const user = fixture<UserResponse>('me');
const opt = fixture<OptimizationResponse>('optimize_celf');

const nav = (name: RegExp) => userEvent.click(within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('button', { name }));
/** Renders the dashboard and opens a section (the Campaign Optimizer unless told otherwise). */
async function renderDashboard(section: RegExp | null = /^Budget Optimizer/) {
  const out = render(<ToastProvider><DashboardView user={user} onBackToLanding={() => {}} onOpenAuth={() => {}} onLogout={() => {}} /></ToastProvider>);
  if (section) await nav(section);
  return out;
}

describe('dashboard shell', () => {
  it('shows live backend status and dataset metadata from the API, not fixed badges', async () => {
    mockApi(baseRoutes());
    await renderDashboard();
    await waitFor(() => expect(screen.getByTestId('engine-status').textContent).toMatch(/Ready · Redis disabled/));
    const meta = fixture<{ dataset_version: string }>('metadata');
    expect(await screen.findByText(new RegExp(meta.dataset_version.replace(/[.+]/g, '\\$&')))).toBeTruthy();
    expect(screen.queryByText(/88%|2,140|99\.8%|42ms/)).toBeNull();
  });

  it('reports an unreachable backend instead of "online"', async () => {
    mockApi({ ...baseRoutes(), 'GET /ready': () => { throw new TypeError('Failed to fetch'); } });
    await renderDashboard();
    await waitFor(() => expect(screen.getByTestId('engine-status').textContent).toMatch(/API unreachable/));
  });

  it('keeps a mobile navigation for narrow screens (responsive layout)', async () => {
    mockApi(baseRoutes());
    await renderDashboard();
    expect(screen.getByRole('navigation', { name: 'Main navigation' }).closest('aside')!.className).toMatch(/hidden md:flex/);
    const menu = screen.getByRole('button', { name: 'Open navigation' });
    expect(menu.className).toMatch(/md:hidden/);
    await userEvent.click(menu);
    const mobile = screen.getByRole('navigation', { name: 'Mobile navigation' });
    await userEvent.click(within(mobile).getByRole('button', { name: /Community Detection/ }));
    expect(screen.queryByRole('navigation', { name: 'Mobile navigation' })).toBeNull();
    expect(window.location.hash).toBe('#/communities');
  });
});

describe('optimizer', () => {
  it('validates the budget before sending anything', async () => {
    const api = mockApi(baseRoutes());
    await renderDashboard();
    const budget = await screen.findByLabelText(/campaign budget/i, { selector: '#opt-budget' });
    await userEvent.clear(budget);
    await userEvent.type(budget, '0');
    await userEvent.click(screen.getByRole('button', { name: /run optimization/i }));
    expect(await screen.findByText(/greater than zero/i)).toBeTruthy();
    expect(api.callsTo('POST', '/api/v1/optimize').length).toBe(0);
  });

  it('runs Greedy as a background job (no request timeout) and renders its result', async () => {
    const greedy = { ...opt, algorithm: 'greedy', algorithm_name: 'Greedy (budgeted best-of)' };
    const created = fixture('job_created');
    const completed = { ...fixture<Record<string, unknown>>('job_completed'),
      result: { ...fixture<Record<string, unknown>>('compare'), algorithms: ['greedy'], ranking_by_expected_spread: ['greedy'], results: { greedy }, failures: {} } };
    let polls = 0;
    const api = mockApi({
      ...baseRoutes(),
      'POST /api/v1/optimize/compare/jobs': { status: 202, body: created },
      'GET /api/v1/jobs/': () => { polls += 1; return { body: polls < 2 ? { ...completed, status: 'running', result: null, finished_at: null } : completed }; },
    });
    await renderDashboard();
    await screen.findByRole('option', { name: 'FinTech' });
    await userEvent.selectOptions(screen.getByLabelText(/^algorithm/i), 'greedy');
    await userEvent.click(screen.getByRole('button', { name: /run optimization/i }));
    expect(await screen.findByTestId('optimizer-background-note')).toBeTruthy();
    await screen.findByTestId('optimizer-summary', {}, { timeout: 8000 });
    expect(polls).toBeGreaterThanOrEqual(2);
    expect(api.callsTo('POST', '/api/v1/optimize/greedy')).toHaveLength(0);
    expect((api.callsTo('POST', '/api/v1/optimize/compare/jobs')[0].body as { algorithms: string[]; budget: number }))
      .toMatchObject({ algorithms: ['greedy'], budget: 50000 });
  });

  it('sends the selected algorithm and filters, and renders the backend result fields', async () => {
    const api = mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf-plus-plus': { body: { ...opt, algorithm: 'celf_pp', algorithm_name: 'CELF++' } } });
    await renderDashboard();
    await screen.findByRole('option', { name: 'FinTech' });
    await userEvent.selectOptions(screen.getByLabelText(/^algorithm/i), 'celf_pp');
    await userEvent.selectOptions(screen.getByLabelText(/b2b industry/i, { selector: '#opt-industry' }), 'FinTech');
    await userEvent.click(screen.getByLabelText(/active accounts only/i, { selector: 'input' }));
    await userEvent.click(screen.getByRole('button', { name: /run optimization/i }));
    await screen.findByTestId('optimizer-summary');
    const body = api.callsTo('POST', '/api/v1/optimize/celf-plus-plus')[0].body as Record<string, unknown>;
    expect(body).toMatchObject({ budget: 50000, industry_filter: 'FinTech', niche_filter: null, active_only: false, locked_seed_ids: [] });

    const summary = screen.getByTestId('optimizer-summary');
    expect(within(summary).getByText(String(opt.seed_count))).toBeTruthy();
    expect(within(summary).getByText(opt.expected_ic_spread.toFixed(1))).toBeTruthy();
    expect(within(summary).getByText(`${opt.spread_percentage.toFixed(2)}%`)).toBeTruthy();
    const first = opt.selected_influencers[0];
    expect(screen.getAllByText(first.influencer_id).length).toBeGreaterThan(0);
    expect(screen.getAllByText(first.selection_reason).length).toBeGreaterThan(0);
    expect(screen.queryByText(/34,803|Engaged Viewers|10,000/)).toBeNull();
    expect(screen.queryByText(/Seed Micro-Bridge|Cluster Anchor/)).toBeNull(); // no index-based roles
  });

  it('passes locked creators to the backend on the next run', async () => {
    const api = mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf': { body: opt } });
    await renderDashboard();
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    const target = opt.selected_influencers[1].influencer_id;
    await userEvent.click(await screen.findByRole('button', { name: `Lock ${target}` }));
    expect(await screen.findByText(/Locked creators changed since this run/)).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: /run optimization/i }));
    await waitFor(() => expect(api.callsTo('POST', '/api/v1/optimize/celf').length).toBe(2));
    expect((api.callsTo('POST', '/api/v1/optimize/celf')[1].body as { locked_seed_ids: string[] }).locked_seed_ids).toEqual([target]);
  });

  it('shows a backend validation failure and never a fabricated result', async () => {
    mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf': { status: 422, body: { detail: 'Locked seeds cost INR 60,000.00, more than the budget' } } });
    await renderDashboard();
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    expect(await screen.findByText(/Invalid request/)).toBeTruthy();
    expect(screen.getByText(/more than the budget/)).toBeTruthy();
    expect(screen.queryByTestId('optimizer-summary')).toBeNull();
  });

  it('shows a computation failure (500) as such', async () => {
    mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf': { status: 500, body: { detail: 'Internal error' } } });
    await renderDashboard();
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    expect(await screen.findByText(/Backend computation failed/)).toBeTruthy();
  });
});

describe('Monte Carlo', () => {
  it('shows an empty state before any optimization (no hardcoded seeds)', async () => {
    mockApi(baseRoutes());
    await renderDashboard();
    await nav(/^Monte Carlo/);
    expect(await screen.findByText(/No optimization result yet/)).toBeTruthy();
    expect(screen.queryByText(/user_356|user_3524/)).toBeNull();
  });

  it('evaluates exactly the seeds of the latest optimization and shows the response statistics', async () => {
    const mc = fixture<{ expected_spread: number; standard_deviation: number; simulation_count: number; random_seed: number }>('monte_carlo');
    const api = mockApi({
      ...baseRoutes(),
      'POST /api/v1/optimize/celf': { body: opt },
      'POST /api/v1/evaluate/monte-carlo': { body: mc },
    });
    await renderDashboard();
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    await screen.findByTestId('optimizer-summary');
    await nav(/^Monte Carlo/);
    fireEvent.change(await screen.findByLabelText(/simulations/i), { target: { value: '200' } });
    await userEvent.click(screen.getByRole('button', { name: /run monte carlo/i }));
    const result = await screen.findByTestId('mc-result');
    const body = api.callsTo('POST', '/api/v1/evaluate/monte-carlo')[0].body as Record<string, unknown>;
    expect(body).toEqual({ seed_ids: opt.seed_ids, num_simulations: 200, random_seed: opt.evaluation.random_seed });
    expect(within(result).getByText(mc.expected_spread.toFixed(2))).toBeTruthy();
    expect(within(result).getByText(mc.standard_deviation.toFixed(2))).toBeTruthy();
    expect(screen.queryByText(/147,606/)).toBeNull();
  });
});

describe('overview ledger', () => {
  it('runs the comparison job, polls it and ranks algorithms by expected spread', async () => {
    const created = fixture('job_created');
    const completed = { ...fixture<Record<string, unknown>>('job_completed'), result: fixture('compare') };
    let polls = 0;
    const api = mockApi({
      ...baseRoutes(),
      'POST /api/v1/optimize/compare/jobs': { status: 202, body: created },
      'GET /api/v1/jobs/': () => { polls += 1; return { body: polls < 2 ? { ...completed, status: 'running', result: null, finished_at: null } : completed }; },
    });
    await renderDashboard();
    await nav(/^Algorithm Comparison/);
    await userEvent.click(await within(screen.getByRole('main')).findByRole('button', { name: /compare all models/i }));
    const verdict = await screen.findByTestId('comparison-verdict', {}, { timeout: 6000 });
    expect(polls).toBeGreaterThanOrEqual(2);
    expect((api.callsTo('POST', '/api/v1/optimize/compare/jobs')[0].body as { budget: number }).budget).toBe(50000);
    const cmp = fixture<{ ranking_by_expected_spread: string[]; results: Record<string, { algorithm_name: string }> }>('compare');
    const rows = screen.getAllByRole('row').slice(1).filter((r) => r.querySelector('td'));
    expect(within(rows[0]).getByText(cmp.results[cmp.ranking_by_expected_spread[0]].algorithm_name)).toBeTruthy();
    expect(verdict.textContent).not.toMatch(/Temporal GNN|winner|12\.7/i);
  });
});
