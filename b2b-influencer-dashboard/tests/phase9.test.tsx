/**
 * Phase 9 — gaps in page coverage, plus the client/backend contract.
 *
 * Mocked responses here are real backend captures (tests/fixtures/api); they
 * test how the UI handles responses, never whether the backend is correct.
 * Backend correctness is covered by backend/tests and the Playwright journey.
 */
import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DashboardView } from '../app/components/DashboardView';
import { ToastProvider } from '../app/components/ui/Toast';
import { NLPScorerView } from '../app/components/NLPScorerView';
import { WorkspaceProvider } from '../app/lib/workspace';
import { baseRoutes, fixture, mockApi } from './mockApi';
import type { OptimizationResponse, UserResponse } from '../app/lib/api';

const user = fixture<UserResponse>('me');
const opt = fixture<OptimizationResponse>('optimize_celf');
const relevance = fixture<{ items: Record<string, unknown>[]; total_matches: number }>('relevance_upi');
const nav = (name: RegExp) =>
  userEvent.click(within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('button', { name }));
async function renderDashboard(section: RegExp | null = /^Budget Optimizer/) {
  const out = render(<ToastProvider><DashboardView user={user} onBackToLanding={() => {}} onOpenAuth={() => {}} onLogout={() => {}} /></ToastProvider>);
  if (section) await nav(section);
  return out;
}

// ── contract: every path the client calls exists in the backend OpenAPI ──
describe('client ↔ OpenAPI contract', () => {
  const root = path.resolve(__dirname, '..');
  const spec = JSON.parse(fs.readFileSync(path.resolve(root, '../backend/openapi.json'), 'utf8')) as {
    info: { version: string }; paths: Record<string, Record<string, unknown>>; components: { schemas: Record<string, unknown> };
  };
  const src = fs.readFileSync(path.join(root, 'app/lib/api.ts'), 'utf8');
  const templates = Object.keys(spec.paths).map((p) => ({ p, re: new RegExp('^' + p.replace(/\{[^}]+\}/g, '[^/]+') + '$') }));

  it('every request path in app/lib/api.ts is a documented backend route', () => {
    const literal = [...src.matchAll(/['`](\/(?:api|health|ready)[^'`]*)['`]/g)].map((m) => m[1].replace(/\$\{[^}]+\}/g, 'X'));
    expect(literal.length).toBeGreaterThan(20);
    const unknown = literal.filter((p) => !templates.some((t) => t.re.test(p)));
    expect(unknown).toEqual([]);
  });

  it('every optimizer the UI offers maps to a backend route', () => {
    const block = src.slice(src.indexOf('const OPTIMIZE_PATHS'), src.indexOf('};', src.indexOf('const OPTIMIZE_PATHS')));
    const paths = [...block.matchAll(/'(\/api\/v1\/optimize[^']*)'/g)].map((m) => m[1]);
    expect(paths.length).toBe(7);
    for (const p of paths) expect(spec.paths[p]?.post, p).toBeTruthy();
  });

  it('the generated runtime schemas come from the same OpenAPI version', () => {
    const schemas = JSON.parse(fs.readFileSync(path.join(root, 'app/lib/api-schemas.json'), 'utf8')) as Record<string, unknown>;
    const names = Object.keys((schemas as { schemas?: Record<string, unknown> }).schemas ?? schemas);
    for (const n of ['OptimizationResponse', 'MonteCarloResponse', 'CampaignRelevanceResponse', 'TokenResponse']) {
      expect(names).toContain(n);
      expect(spec.components.schemas[n]).toBeTruthy();
    }
    const types = fs.readFileSync(path.join(root, 'app/lib/api-schema.ts'), 'utf8');
    for (const p of Object.keys(spec.paths)) expect(types.includes(`"${p}"`), p).toBe(true);
  });
});

// ── NLP page ─────────────────────────────────────────────────────────────
describe('campaign relevance page', () => {
  const caps = { 'GET /api/v1/nlp/capabilities': { body: fixture('nlp_capabilities') } };

  async function score(keywords: string[]) {
    const kw = await screen.findByPlaceholderText(/kubernetes/i);
    for (const k of keywords) await userEvent.type(kw, `${k}{enter}`);
    await userEvent.click(screen.getByRole('button', { name: /score creators/i }));
  }

  it('sends the typed keywords and keeps the backend ranking order', async () => {
    const items = relevance.items.map((it, i) => ({ ...it, final_relevance_score: 0.9 - i * 0.1, keyword_relevance_score: 0.9 - i * 0.1 }));
    const api = mockApi({ ...caps, 'POST /api/v1/nlp/score-relevance': { body: { ...relevance, items } } });
    render(<WorkspaceProvider><NLPScorerView /></WorkspaceProvider>);
    await score(['UPI', 'payments']);
    await screen.findByText(items[0].influencer_id as string);
    const body = api.callsTo('POST', '/api/v1/nlp/score-relevance')[0].body as { keywords: string[]; min_score: number };
    expect(body.keywords).toEqual(['UPI', 'payments']);
    expect(body.min_score).toBe(0);
    const ids = items.map((i) => i.influencer_id as string);
    const text = document.body.textContent ?? '';
    const pos = ids.map((id) => text.indexOf(id));
    expect(pos.every((p) => p >= 0)).toBe(true);
    expect([...pos].sort((a, b) => a - b)).toEqual(pos);           // rendered in the backend's order
  });

  it('shows missing semantic and sentiment data as unavailable, never as zero', async () => {
    mockApi({ ...caps, 'POST /api/v1/nlp/score-relevance': { body: relevance } });
    render(<WorkspaceProvider><NLPScorerView /></WorkspaceProvider>);
    expect(await screen.findByText(/Sentiment: unavailable/)).toBeTruthy();
    expect(screen.getByText(/Semantic similarity: unavailable/)).toBeTruthy();
    await score(['UPI']);
    await screen.findByText(relevance.items[0].influencer_id as string);
    expect(screen.getAllByText(/semantic unavailable/i).length).toBeGreaterThan(0);
    expect(screen.queryByText(/semantic 0\.0+\b/)).toBeNull();
  });

  it('shows an empty result set as empty', async () => {
    mockApi({ ...caps, 'POST /api/v1/nlp/score-relevance': { body: { ...relevance, items: [], total_matches: 0, total_scored: 0 } } });
    render(<WorkspaceProvider><NLPScorerView /></WorkspaceProvider>);
    await score(['zzqq unrelated']);
    expect(await screen.findByText(/No creators passed the filters/)).toBeTruthy();
    expect(screen.queryByText(relevance.items[0].influencer_id as string)).toBeNull();
  });

  it('shows an API failure without inventing results', async () => {
    mockApi({ ...caps, 'POST /api/v1/nlp/score-relevance': { status: 503, body: { detail: 'NLP relevance unavailable: vocabulary missing' } } });
    render(<WorkspaceProvider><NLPScorerView /></WorkspaceProvider>);
    await score(['UPI']);
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toMatch(/vocabulary missing/);
    expect(screen.queryByText(relevance.items[0].influencer_id as string)).toBeNull();
  });
});

// ── optimizer audit trail and Monte Carlo interval ──────────────────────
describe('optimizer audit trail', () => {
  it('lists every selection step from the backend with its marginal gain', async () => {
    mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf': { body: opt } });
    await renderDashboard();
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    await screen.findByTestId('optimizer-summary');
    const rows = screen.getAllByRole('row').filter((r) => r.querySelector('td'));
    expect(rows.length).toBe(opt.selected_influencers.length);
    const first = opt.selected_influencers[0];
    expect(within(rows[0]).getByText(String(first.selection_order))).toBeTruthy();
    expect(within(rows[0]).getByText(first.influencer_id)).toBeTruthy();
    expect(within(rows[0]).getByText(first.marginal_gain.toFixed(2))).toBeTruthy();
    const [lo, hi] = opt.evaluation.confidence_interval;
    expect(screen.getByText(new RegExp(`95% CI ${lo.toFixed(1)}`))).toBeTruthy();
    expect(screen.getByText(new RegExp(hi.toFixed(1)))).toBeTruthy();
  });
});

describe('Monte Carlo confidence interval', () => {
  it('shows the interval the backend computed', async () => {
    const mc = fixture<{ confidence_interval: [number, number]; confidence_level: number }>('monte_carlo');
    mockApi({ ...baseRoutes(), 'POST /api/v1/optimize/celf': { body: opt }, 'POST /api/v1/evaluate/monte-carlo': { body: mc } });
    await renderDashboard();
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    await screen.findByTestId('optimizer-summary');
    await nav(/^Monte Carlo/);
    await userEvent.click(await screen.findByRole('button', { name: /run monte carlo/i }));
    const result = await screen.findByTestId('mc-result');
    expect(within(result).getAllByText(/95% confidence interval/).length).toBeGreaterThan(0);
    expect(within(result).getByText(`${mc.confidence_interval[0].toFixed(1)} – ${mc.confidence_interval[1].toFixed(1)}`)).toBeTruthy();
  });
});

// ── no hardcoded fallback data anywhere when the backend fails ──────────
describe('backend failure sweep', () => {
  it('every section shows an error or empty state, never demo data, when every call fails', async () => {
    const fail = () => ({ status: 500, body: { detail: 'Internal server error.' } });
    mockApi({
      'GET /health': fail, 'GET /ready': fail, 'GET /api/auth/me': { body: user }, 'GET /api/v1': fail, 'POST /api/v1': fail,
    });
    await renderDashboard();
    await waitFor(() => expect(screen.getByTestId('engine-status').textContent).toMatch(/unreachable|failed|unavailable/i));
    // optimizer: run, expect failure
    await userEvent.click(await screen.findByRole('button', { name: /run optimization/i }));
    expect(await screen.findByText(/Backend computation failed/)).toBeTruthy();
    for (const section of [/^Overview/, /Network Topology/, /Influencer Explorer/, /Network Analytics/, /Community Detection/, /Influence Propagation/, /^Algorithm Comparison/, /^Monte Carlo/, /Campaign Relevance/, /^Campaigns/, /^Reports/, /^Settings/]) {
      await nav(section);
      await waitFor(() => {
        const main = screen.getByRole('main');
        const hasState = within(main).queryAllByRole('alert').length > 0 || /No optimization result yet|No optimization yet|No results yet|No seeds yet|not run|Compare all models|Download the data/i.test(main.textContent ?? '');
        expect(hasState, String(section)).toBe(true);
      });
      const text = screen.getByRole('main').textContent ?? '';
      expect(text, String(section)).not.toMatch(/user_\d+/);          // no creator from anywhere but the API
      expect(text, String(section)).not.toMatch(/4,500|18,009|Synthetic Creator/);
    }
  });
});
