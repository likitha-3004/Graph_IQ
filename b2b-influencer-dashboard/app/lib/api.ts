/**
 * GraphIQ API endpoints (backend API 6.x).
 *
 * Types come from api-schema.ts and runtime schemas from api-schemas.json, both
 * generated from the backend's OpenAPI document by `npm run sync:api`. Every call
 * goes through http.request(), which adds auth, timeouts, cancellation, structured
 * errors and response validation. No function here ever returns made-up data.
 */
import type { components } from './api-schema';
import { LONG_TIMEOUT_MS, request } from './http';

type S = components['schemas'];

export type HealthResponse = S['HealthResponse'];
export type ReadinessResponse = S['ReadinessResponse'];
export type TokenResponse = S['TokenResponse'];
export type RegisterResponse = S['RegisterResponse'];
export type UserResponse = S['UserResponse'];
export type TaxonomyResponse = S['TaxonomyResponse'];
export type DatasetMetadataResponse = S['DatasetMetadataResponse'];
export type EngineInfoResponse = S['EngineInfoResponse'];
export type CampaignRequest = S['CampaignRequest'];
export type CompareRequest = S['CompareRequest'];
export type OptimizationResponse = S['OptimizationResponse'];
export type SelectedInfluencer = S['SelectedInfluencer'];
export type CompareResponse = S['CompareResponse'];
export type JobCreatedResponse = S['JobCreatedResponse'];
export type JobStatusResponse = S['JobStatusResponse'];
export type MonteCarloResponse = S['MonteCarloResponse'];
export type SampleResponse = S['SampleResponse'];
export type EgoResponse = S['EgoResponse'];
export type CommunitySubgraphResponse = S['CommunitySubgraphResponse'];
export type TopologyNode = S['TopologyNode'];
export type EdgeRecord = S['EdgeRecord'];
export type NeighborsResponse = S['NeighborsResponse'];
export type NeighborItem = S['NeighborItem'];
export type EdgeDetailsResponse = S['EdgeDetailsResponse'];
export type NodeDetailsResponse = S['NodeDetailsResponse'];
export type CommunitiesResponse = S['CommunitiesResponse'];
export type CommunitySummary = S['CommunitySummary'];
export type CampaignRelevanceRequest = S['CampaignRelevanceRequest'];
export type CampaignRelevanceResponse = S['CampaignRelevanceResponse'];
export type RelevanceItem = S['RelevanceItem'];
export type NLPCapabilitiesResponse = S['NLPCapabilitiesResponse'];
export type AlgorithmKey = NonNullable<CompareRequest['algorithms']>[number];

/** Optimizer keys and display names, matching backend services/optimization_service.py. */
export const ALGORITHMS: { key: AlgorithmKey; name: string; classification: 'approximation' | 'heuristic' }[] = [
  { key: 'celf', name: 'CELF', classification: 'approximation' },
  { key: 'celf_pp', name: 'CELF++', classification: 'approximation' },
  { key: 'greedy', name: 'Greedy (budgeted best-of)', classification: 'approximation' },
  { key: 'blii', name: 'BLII', classification: 'heuristic' },
  { key: 'community', name: 'Community-aware optimizer', classification: 'heuristic' },
  { key: 'prefilter_celf', name: 'Heuristic Pre-filter + CELF', classification: 'heuristic' },
  { key: 'growth_recency', name: 'Growth and Recency Heuristic', classification: 'heuristic' },
];

const OPTIMIZE_PATHS: Record<AlgorithmKey, string> = {
  blii: '/api/v1/optimize',
  greedy: '/api/v1/optimize/greedy',
  celf: '/api/v1/optimize/celf',
  celf_pp: '/api/v1/optimize/celf-plus-plus',
  community: '/api/v1/optimize/community',
  prefilter_celf: '/api/v1/optimize/prefilter-celf',
  growth_recency: '/api/v1/optimize/growth-recency',
};

/** Narrows a string (a select value or a stored setting) to a known optimizer key without a cast. */
export function toAlgorithmKey(value: string | null | undefined): AlgorithmKey | null {
  return ALGORITHMS.find((a) => a.key === value)?.key ?? null;
}

/** Limits enforced by the backend (config.py); checked client-side before sending. */
export const LIMITS = {
  budgetMax: 100_000_000,
  simulationsMin: 10,
  simulationsMax: 500,
  graphNodesMax: 400,
  nlpTopNMax: 100,
  keywordsMax: 20,
  keywordLengthMax: 50,
  lockedSeedsMax: 50,
} as const;

type Opt = { signal?: AbortSignal };

// ── system ────────────────────────────────────────────────────────────
export const getHealth = (o: Opt = {}) =>
  request<HealthResponse>('/health', { schema: 'HealthResponse', auth: false, signal: o.signal, timeoutMs: 8000 });

/** /ready answers 503 with a full body when not ready; that body is returned, not thrown. */
export const getReadiness = (o: Opt = {}) =>
  request<ReadinessResponse>('/ready', { schema: 'ReadinessResponse', auth: false, signal: o.signal, timeoutMs: 8000, acceptStatus: [503] });

export const getDatasetMetadata = (o: Opt = {}) =>
  request<DatasetMetadataResponse>('/api/v1/dataset/metadata', { schema: 'DatasetMetadataResponse', signal: o.signal });

export const getTaxonomy = (o: Opt = {}) =>
  request<TaxonomyResponse>('/api/v1/niches', { schema: 'TaxonomyResponse', signal: o.signal });

export const getEngineInfo = (o: Opt = {}) =>
  request<EngineInfoResponse>('/api/v1/engine/info', { schema: 'EngineInfoResponse', signal: o.signal });

// ── auth ──────────────────────────────────────────────────────────────
export const login = (username: string, password: string) =>
  request<TokenResponse>('/api/auth/login', { schema: 'TokenResponse', auth: false, form: { username, password } });

export const register = (username: string, password: string, email: string) =>
  request<RegisterResponse>('/api/auth/register', {
    schema: 'RegisterResponse', auth: false, json: { username, password, email },
  });

/** Validates the current token; a 401 here clears the session through the global handler. */
export const getMe = (o: Opt = {}) => request<UserResponse>('/api/auth/me', { schema: 'UserResponse', signal: o.signal });

export const logout = () => request<S['LogoutResponse']>('/api/auth/logout', { schema: 'LogoutResponse', method: 'POST' });

// ── optimization ──────────────────────────────────────────────────────
export const optimize = (algorithm: AlgorithmKey, body: CampaignRequest, o: Opt = {}) =>
  request<OptimizationResponse>(OPTIMIZE_PATHS[algorithm], {
    schema: 'OptimizationResponse', json: body, signal: o.signal, timeoutMs: LONG_TIMEOUT_MS,
  });

/** Starts a background comparison (all seven optimizers take ~10–25 s). */
export const startCompareJob = (body: CompareRequest, o: Opt = {}) =>
  request<JobCreatedResponse>('/api/v1/optimize/compare/jobs', { schema: 'JobCreatedResponse', json: body, signal: o.signal });

export const getJob = (jobId: string, o: Opt = {}) =>
  request<JobStatusResponse>(`/api/v1/jobs/${encodeURIComponent(jobId)}`, { schema: 'JobStatusResponse', signal: o.signal });

export const cancelJob = (jobId: string) =>
  request<JobStatusResponse>(`/api/v1/jobs/${encodeURIComponent(jobId)}`, { schema: 'JobStatusResponse', method: 'DELETE' });

// ── evaluation ────────────────────────────────────────────────────────
export const runMonteCarlo = (seedIds: string[], numSimulations: number, randomSeed: number, o: Opt = {}) =>
  request<MonteCarloResponse>('/api/v1/evaluate/monte-carlo', {
    schema: 'MonteCarloResponse',
    json: { seed_ids: seedIds, num_simulations: numSimulations, random_seed: randomSeed },
    signal: o.signal,
    timeoutMs: LONG_TIMEOUT_MS,
  });

// ── graph & analytics ─────────────────────────────────────────────────
export interface SampleQuery {
  max_nodes?: number;
  hubs?: number;
  rank_by?: string;
  community_id?: number | null;
  industry?: string | null;
  niche?: string | null;
}
export const getGraphSample = (q: SampleQuery, o: Opt = {}) =>
  request<SampleResponse>('/api/v1/graph/sample', { schema: 'SampleResponse', query: { ...q }, signal: o.signal });

export const getEgoGraph = (nodeId: string, radius = 1, maxNodes = 60, o: Opt & { direction?: 'in' | 'out' | 'both' } = {}) =>
  request<EgoResponse>(`/api/v1/graph/ego/${encodeURIComponent(nodeId)}`, {
    schema: 'EgoResponse', query: { radius, max_nodes: maxNodes, ...(o.direction ? { direction: o.direction } : {}) }, signal: o.signal,
  });

export const getCommunitySubgraph = (communityId: number, maxNodes = 150, o: Opt = {}) =>
  request<CommunitySubgraphResponse>(`/api/v1/graph/community/${communityId}`, {
    schema: 'CommunitySubgraphResponse', query: { max_nodes: maxNodes }, signal: o.signal,
  });

export const getNeighbors = (nodeId: string, direction: 'in' | 'out' | 'both', page = 1, pageSize = 20, o: Opt = {}) =>
  request<NeighborsResponse>(`/api/v1/graph/neighbors/${encodeURIComponent(nodeId)}`, {
    schema: 'NeighborsResponse', query: { direction, page, page_size: pageSize }, signal: o.signal,
  });

export const getEdgeDetails = (source: string, target: string, o: Opt = {}) =>
  request<EdgeDetailsResponse>(`/api/v1/graph/edges/${encodeURIComponent(source)}/${encodeURIComponent(target)}`, {
    schema: 'EdgeDetailsResponse', signal: o.signal,
  });

export const getNodeDetails = (nodeId: string, o: Opt = {}) =>
  request<NodeDetailsResponse>(`/api/v1/analytics/nodes/${encodeURIComponent(nodeId)}`, {
    schema: 'NodeDetailsResponse', signal: o.signal,
  });

export const getCommunities = (page = 1, pageSize = 200, o: Opt = {}) =>
  request<CommunitiesResponse>('/api/v1/analytics/communities', {
    schema: 'CommunitiesResponse', query: { page, page_size: pageSize }, signal: o.signal,
  });

// ── NLP ───────────────────────────────────────────────────────────────
export const getNlpCapabilities = (o: Opt = {}) =>
  request<NLPCapabilitiesResponse>('/api/v1/nlp/capabilities', { schema: 'NLPCapabilitiesResponse', signal: o.signal });

export const scoreCampaignRelevance = (body: Partial<CampaignRelevanceRequest>, o: Opt = {}) =>
  request<CampaignRelevanceResponse>('/api/v1/nlp/score-relevance', {
    schema: 'CampaignRelevanceResponse', json: body, signal: o.signal,
  });

// ── graph analytics (rankings, statistics) ────────────────────────────
export type GraphStatsResponse = S['GraphStatsResponse'];
export type RankingResponse = S['RankingResponse'];
export type RankingItem = S['RankingItem'];

/** Ranking metrics accepted by /api/v1/analytics/rankings (backend graphiq_analytics RANK_KEYS). */
export const RANK_METRICS: { key: string; label: string }[] = [
  { key: 'influence_score', label: 'Influence score' },
  { key: 'expected_spread', label: 'Single-seed expected spread' },
  { key: 'pagerank', label: 'PageRank' },
  { key: 'betweenness', label: 'Betweenness (−ln p paths)' },
  { key: 'degree_centrality', label: 'Degree centrality' },
  { key: 'closeness', label: 'Out-closeness' },
  { key: 'out_degree', label: 'Out-degree' },
  { key: 'in_degree', label: 'In-degree' },
  { key: 'out_strength', label: 'Out-strength (Σp)' },
];

export const getGraphStats = (o: Opt = {}) =>
  request<GraphStatsResponse>('/api/v1/graph/stats', { schema: 'GraphStatsResponse', signal: o.signal });

export interface RankingQuery {
  rank_by: string;
  order?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
  active_only?: boolean;
  industry?: string | null;
  niche?: string | null;
  community_id?: number | null;
  /** Case-insensitive substring of the creator id or name (backend filter, applied before paging). */
  search?: string | null;
  /** Stored cost_quote bounds in INR (backend filter). */
  min_cost?: number | null;
  max_cost?: number | null;
  /** Minimum stored influence score, 0–1 (backend filter). */
  min_influence_score?: number | null;
}
export const getRankings = (q: RankingQuery, o: Opt = {}) =>
  request<RankingResponse>('/api/v1/analytics/rankings', { schema: 'RankingResponse', query: { ...q }, signal: o.signal });

// ── campaigns (per-user, persisted) ───────────────────────────────────
export type CampaignDetail = S['CampaignDetail'];
export type CampaignSummary = S['CampaignSummary'];
export type CampaignListResponse = S['CampaignListResponse'];
export type CampaignRunSummary = S['CampaignRunSummary'];
export type CampaignRunResponse = S['CampaignRunResponse'];
export type CampaignRunListResponse = S['CampaignRunListResponse'];
export type CampaignCreateRequest = S['CampaignCreateRequest'];
export type CampaignUpdateRequest = S['CampaignUpdateRequest'];

const C = '/api/v1/campaigns';
const cid = (id: string) => `${C}/${encodeURIComponent(id)}`;

export const listCampaigns = (o: Opt = {}) =>
  request<CampaignListResponse>(C, { schema: 'CampaignListResponse', signal: o.signal });
export const createCampaign = (body: CampaignCreateRequest) =>
  request<CampaignDetail>(C, { schema: 'CampaignDetail', json: body });
export const getCampaign = (id: string, o: Opt = {}) =>
  request<CampaignDetail>(cid(id), { schema: 'CampaignDetail', signal: o.signal });
export const updateCampaign = (id: string, body: CampaignUpdateRequest) =>
  request<CampaignDetail>(cid(id), { schema: 'CampaignDetail', json: body, method: 'PATCH' });
export const deleteCampaign = (id: string) =>
  request<S['CampaignDeletedResponse']>(cid(id), { schema: 'CampaignDeletedResponse', method: 'DELETE' });
export const optimizeCampaign = (id: string, algorithm?: AlgorithmKey) =>
  request<CampaignRunResponse>(`${cid(id)}/optimize`, {
    schema: 'CampaignRunResponse', json: algorithm ? { algorithm } : {}, timeoutMs: LONG_TIMEOUT_MS,
  });
export const simulateCampaign = (id: string, numSimulations: number, randomSeed: number) =>
  request<CampaignRunResponse>(`${cid(id)}/simulate`, {
    schema: 'CampaignRunResponse', json: { num_simulations: numSimulations, random_seed: randomSeed }, timeoutMs: LONG_TIMEOUT_MS,
  });
export const campaignRelevance = (id: string) =>
  request<CampaignRunResponse>(`${cid(id)}/relevance`, { schema: 'CampaignRunResponse', method: 'POST' });
export const campaignCompareJob = (id: string, algorithms?: AlgorithmKey[]) =>
  request<JobCreatedResponse>(`${cid(id)}/compare/jobs`, {
    schema: 'JobCreatedResponse', json: algorithms ? { algorithms } : {},
  });
export const selectCampaignPortfolio = (id: string, runId: string) =>
  request<CampaignDetail>(`${cid(id)}/portfolio`, { schema: 'CampaignDetail', json: { run_id: runId }, method: 'PUT' });
export const listCampaignRuns = (id: string, o: Opt = {}) =>
  request<CampaignRunListResponse>(`${cid(id)}/runs`, { schema: 'CampaignRunListResponse', signal: o.signal });
export const getCampaignRun = (id: string, runId: string, o: Opt = {}) =>
  request<CampaignRunResponse>(`${cid(id)}/runs/${encodeURIComponent(runId)}`, { schema: 'CampaignRunResponse', signal: o.signal });

// ── dashboard and communities ─────────────────────────────────────────
export type DashboardResponse = S['DashboardResponse'];
export type CommunityResponse = S['CommunityResponse'];
export type NodeSummary = S['NodeSummary'];

export const getDashboardSummary = (top = 8, o: Opt = {}) =>
  request<DashboardResponse>('/api/v1/dashboard/summary', { schema: 'DashboardResponse', query: { top }, signal: o.signal });
export const getCommunity = (communityId: number, o: Opt = {}) =>
  request<CommunityResponse>(`/api/v1/analytics/communities/${communityId}`, { schema: 'CommunityResponse', signal: o.signal });

// ── evaluation helpers ────────────────────────────────────────────────
export type MarginalGainResponse = S['MarginalGainResponse'];
export type AnalyticsSummaryResponse = S['AnalyticsSummaryResponse'];
export const getMarginalGain = (seedIds: string[], candidateId: string, numSimulations: number, randomSeed: number, o: Opt = {}) =>
  request<MarginalGainResponse>('/api/v1/evaluate/marginal-gain', {
    schema: 'MarginalGainResponse', json: { seed_ids: seedIds, candidate_id: candidateId, num_simulations: numSimulations, random_seed: randomSeed },
    signal: o.signal, timeoutMs: LONG_TIMEOUT_MS,
  });
export const getAnalyticsSummary = (o: Opt = {}) =>
  request<AnalyticsSummaryResponse>('/api/v1/analytics/summary', { schema: 'AnalyticsSummaryResponse', signal: o.signal });

// ── administration (admin role only; the backend answers 403 otherwise) ─
export type AdminUsersResponse = S['AdminUsersResponse'];
export type AdminUserItem = S['AdminUserItem'];
export const listUsers = (o: Opt = {}) =>
  request<AdminUsersResponse>('/api/admin/users', { schema: 'AdminUsersResponse', signal: o.signal });
export const setUserDisabled = (username: string, disabled: boolean) =>
  request<AdminUserItem>(disabled ? `/api/admin/users/${encodeURIComponent(username)}/disable` : `/api/admin/users/${encodeURIComponent(username)}/enable`,
    { schema: 'AdminUserItem', method: 'POST' });
