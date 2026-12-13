import { describe, expect, it, vi } from 'vitest';
import { fixture, mockApi } from './mockApi';
import { validateResponse, SchemaError, type SchemaName } from '../app/lib/validate';
import { ApiError, onUnauthorized, request, setAuthToken } from '../app/lib/http';
import { formatCompact, formatMoney, formatPercent, fromInr, toInr, usdAvailable } from '../app/lib/format';
import { DEFAULT_CAMPAIGN, toCampaignRequest, validateCampaign } from '../app/lib/campaign';
import { comparability, leaderOf } from '../app/components/optimization/ComparisonTable';
import { histogram } from '../app/components/MonteCarloPanel';
import type { CompareResponse, TaxonomyResponse } from '../app/lib/api';

describe('response validation (schemas generated from OpenAPI)', () => {
  const cases: [string, SchemaName][] = [
    ['health', 'HealthResponse'], ['ready', 'ReadinessResponse'], ['me', 'UserResponse'], ['niches', 'TaxonomyResponse'],
    ['optimize_celf', 'OptimizationResponse'], ['compare', 'CompareResponse'], ['monte_carlo', 'MonteCarloResponse'],
    ['graph_sample', 'SampleResponse'], ['ego', 'EgoResponse'], ['neighbors_out', 'NeighborsResponse'],
    ['node_details', 'NodeDetailsResponse'], ['edge_details', 'EdgeDetailsResponse'], ['communities', 'CommunitiesResponse'],
    ['nlp_capabilities', 'NLPCapabilitiesResponse'], ['relevance_upi', 'CampaignRelevanceResponse'],
    ['job_created', 'JobCreatedResponse'], ['register', 'RegisterResponse'], ['job_completed', 'JobStatusResponse'], ['metadata', 'DatasetMetadataResponse'],
  ];
  it.each(cases)('real %s response matches %s', (name, schema) => {
    expect(() => validateResponse(schema, fixture(name))).not.toThrow();
  });

  it('rejects missing fields, wrong types and non-finite numbers', () => {
    const opt = fixture<Record<string, unknown>>('optimize_celf');
    const { expected_ic_spread: _drop, ...missing } = opt;
    void _drop;
    expect(() => validateResponse('OptimizationResponse', missing)).toThrow(SchemaError);
    expect(() => validateResponse('OptimizationResponse', { ...opt, total_cost: '29913' })).toThrow(/total_cost/);
    expect(() => validateResponse('HealthResponse', { status: 'ok', version: '1', graph_loaded: true, uptime_s: NaN })).toThrow();
    expect(() => validateResponse('HealthResponse', { status: 'down', version: '1', graph_loaded: true, uptime_s: 1 })).toThrow(/status/);
  });

  it('tolerates extra fields from a newer backend', () => {
    expect(() => validateResponse('HealthResponse', { ...fixture<Record<string, unknown>>('health'), new_field: 1 })).not.toThrow();
  });
});

describe('HTTP client', () => {
  it('attaches the bearer token and validates the body', async () => {
    const api = mockApi({ 'GET /api/auth/me': { body: fixture('me') } });
    setAuthToken('tok-1');
    const me = await request<{ username: string }>('/api/auth/me', { schema: 'UserResponse' });
    expect(me.username).toBe('admin');
    expect(api.calls[0].headers.Authorization).toBe('Bearer tok-1');
    setAuthToken(null);
  });

  it('turns 401 into an unauthorized error and calls the global handler once', async () => {
    mockApi({ 'GET /api/auth/me': { status: 401, body: fixture('err_401') } });
    setAuthToken('expired');
    const handler = vi.fn();
    const off = onUnauthorized(handler);
    await expect(request('/api/auth/me', { schema: 'UserResponse' })).rejects.toMatchObject({ kind: 'unauthorized', status: 401 });
    expect(handler).toHaveBeenCalledTimes(1);
    off();
    setAuthToken(null);
  });

  it('maps 422 validation details to a readable message', async () => {
    mockApi({ 'POST /api/v1/optimize/celf': { status: 422, body: fixture('err_422_budget') } });
    const err = (await request('/api/v1/optimize/celf', { schema: 'OptimizationResponse', json: { budget: -1 } }).catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.kind).toBe('invalid_request');
    expect(err.message).toMatch(/budget/);
  });

  it('distinguishes 403, 404, 503 and 5xx', async () => {
    mockApi({
      'GET /f': { status: 403, body: { detail: 'Administrator role required.' } },
      'GET /a': { status: 404, body: { detail: 'Unknown node' } },
      'GET /b': { status: 503, body: { detail: 'Graph not loaded' } },
      'GET /c': { status: 500, body: { detail: 'boom' } },
    });
    await expect(request('/f', { schema: 'HealthResponse' })).rejects.toMatchObject({ kind: 'forbidden', status: 403 });
    await expect(request('/a', { schema: 'HealthResponse' })).rejects.toMatchObject({ kind: 'not_found' });
    await expect(request('/b', { schema: 'HealthResponse' })).rejects.toMatchObject({ kind: 'unavailable', message: 'Graph not loaded' });
    await expect(request('/c', { schema: 'HealthResponse' })).rejects.toMatchObject({ kind: 'server' });
  });

  it('accepts the /ready 503 body when asked to', async () => {
    mockApi({ 'GET /ready': { status: 503, body: { ...fixture<Record<string, unknown>>('ready'), ready: false, graph_loaded: false } } });
    const r = await request<{ ready: boolean }>('/ready', { schema: 'ReadinessResponse', acceptStatus: [503], auth: false });
    expect(r.ready).toBe(false);
  });

  it('rejects a malformed success body instead of passing it on', async () => {
    mockApi({ 'GET /health': { body: { status: 'ok' } } });
    await expect(request('/health', { schema: 'HealthResponse', auth: false })).rejects.toMatchObject({ kind: 'invalid_response' });
  });

  it('reports network failures, timeouts and caller aborts separately', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    await expect(request('/health', { schema: 'HealthResponse' })).rejects.toMatchObject({ kind: 'network' });

    vi.stubGlobal('fetch', vi.fn((_u: string, init: RequestInit) => new Promise((_r, reject) => {
      init.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
    })));
    await expect(request('/health', { schema: 'HealthResponse', timeoutMs: 20 })).rejects.toMatchObject({ kind: 'timeout' });

    const c = new AbortController();
    const p = request('/health', { schema: 'HealthResponse', signal: c.signal });
    c.abort();
    await expect(p).rejects.toMatchObject({ kind: 'aborted' });
  });
});

describe('formatting', () => {
  it('formats INR and refuses USD without a configured rate', () => {
    expect(formatMoney(50000, 'INR', { digits: 0 })).toBe('₹50,000');
    expect(usdAvailable(null)).toBe(false);
    expect(formatMoney(50000, 'USD', { rate: null, digits: 0 })).toBe('₹50,000'); // never labels INR as USD
    expect(() => toInr(10, 'USD', null)).toThrow();
  });
  it('converts with the configured rate and labels USD', () => {
    expect(formatMoney(8300, 'USD', { rate: 83, digits: 2 })).toBe('$100.00');
    expect(fromInr(8300, 'USD', 83)).toBe(100);
    expect(toInr(100, 'USD', 83)).toBe(8300);
  });
  it('formats percentages, large numbers and missing values consistently', () => {
    expect(formatPercent(1.3933)).toBe('1.39%');
    expect(formatCompact(4500)).toBe('4.5K');
    expect(formatCompact(18009)).toBe('18K');
    expect(formatMoney(null)).toBe('—');
    expect(formatPercent(undefined)).toBe('—');
  });
});

describe('campaign validation', () => {
  const tax = fixture<TaxonomyResponse>('niches');
  it.each([['0', /greater than zero/], ['-5', /number/], ['abc', /number/], ['1000000000', /exceed/]])('budget %s is rejected', (b, msg) => {
    expect(validateCampaign({ ...DEFAULT_CAMPAIGN, budget: b }, 'INR', null, tax).budget).toMatch(msg);
  });
  it('rejects a niche from another industry and too-small max seeds', () => {
    const e = validateCampaign({ ...DEFAULT_CAMPAIGN, industry: 'FinTech', niche: 'Cloud Security', maxSeeds: '1' }, 'INR', null, tax, 2);
    expect(e.niche).toMatch(/not a niche of FinTech/);
    expect(e.maxSeeds).toMatch(/At least 2/);
  });
  it('accepts a valid form and converts USD input to INR', () => {
    expect(validateCampaign({ ...DEFAULT_CAMPAIGN, budget: '50,000' }, 'INR', null, tax)).toEqual({});
    const req = toCampaignRequest({ ...DEFAULT_CAMPAIGN, budget: '100', activeOnly: false }, 'USD', 83, ['user_1']);
    expect(req).toMatchObject({ budget: 8300, active_only: false, locked_seed_ids: ['user_1'], niche_filter: null });
  });
});

describe('comparison verdict', () => {
  const cmp = fixture<CompareResponse>('compare');
  it('declares a tie when the top algorithms have identical expected spread', () => {
    const top = cmp.results[cmp.ranking_by_expected_spread[0]]!.expected_ic_spread;
    const tied = cmp.ranking_by_expected_spread.filter((k) => cmp.results[k]!.expected_ic_spread === top);
    const l = leaderOf(cmp);
    if (tied.length > 1) expect(l).toEqual({ kind: 'tie', keys: tied });
    else expect(l.kind).toBe('leader');
  });
  it('declares no winner when evaluations differ', () => {
    const k = cmp.ranking_by_expected_spread[1];
    const r = cmp.results[k]!;
    const changed = { ...cmp, results: { ...cmp.results, [k]: { ...r, evaluation: { ...r.evaluation, random_seed: 1 } } } } as CompareResponse;
    expect(comparability(changed).comparable).toBe(false);
    expect(leaderOf(changed)).toMatchObject({ kind: 'none' });
  });
  it('reports overlapping confidence intervals with the leader', () => {
    const [a, b] = cmp.ranking_by_expected_spread;
    const ra = cmp.results[a]!;
    const boosted = { ...cmp, results: { ...cmp.results, [a]: { ...ra, expected_ic_spread: ra.expected_ic_spread + 0.01 } } } as CompareResponse;
    const l = leaderOf(boosted);
    expect(l).toMatchObject({ kind: 'leader', key: a });
    if (l.kind === 'leader') expect(l.overlapsWith).toContain(b);
  });
});

describe('Monte Carlo histogram', () => {
  it('bins the backend trial sizes without inventing values', () => {
    const mc = fixture<{ cascade_distribution: number[] }>('monte_carlo');
    const bins = histogram(mc.cascade_distribution);
    expect(bins.reduce((s, b) => s + b.count, 0)).toBe(mc.cascade_distribution.length);
    expect(histogram([])).toEqual([]);
  });
});
