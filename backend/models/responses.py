"""
Response models: the documented contract of every endpoint. They reject
NaN/Infinity (allow_inf_nan=False) and carry one name per concept.
Units: spread = expected activated creators (seeds included); cost = INR.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict


class ResponseModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class _OpenModel(BaseModel):
    """Methodology records: the documented keys are typed; any extra key is passed through."""
    model_config = ConfigDict(allow_inf_nan=False, extra="allow")


class ProbabilityModelInfo(_OpenModel):
    """Independent Cascade configuration used for every simulation (fixed per server)."""
    model: str
    engine_version: Optional[str] = None
    probability_attr: str
    overlap_adjustment: Optional[str] = None
    overlap_attr: Optional[str] = None
    overlap_strength: Optional[float] = None
    missing_policy: Optional[str] = None
    model_hash: Optional[str] = None


class ErrorResponse(ResponseModel):
    detail: Any


# ── auth ──────────────────────────────────────────────────────────────────
class TokenResponse(ResponseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    username: str
    expires_in_minutes: int


class RegisterResponse(TokenResponse):
    message: str


class UserResponse(ResponseModel):
    username: str
    email: Optional[str] = None
    role: str
    created_at: str


class AdminUserItem(ResponseModel):
    username: str
    email: Optional[str] = None
    role: str
    disabled: bool
    created_at: str


class AdminUsersResponse(ResponseModel):
    count: int
    items: List[AdminUserItem]


class LogoutResponse(ResponseModel):
    message: str
    revoked_until: str


# ── system ────────────────────────────────────────────────────────────────
class HealthResponse(ResponseModel):
    status: Literal["ok"]
    version: str
    graph_loaded: bool
    uptime_s: float


class ReadinessResponse(ResponseModel):
    ready: bool
    graph_loaded: bool
    graph_error: Optional[str] = None
    dataset_version: Optional[str] = None
    data_validation_status: Optional[str] = None
    user_store: bool
    redis: Literal["connected", "unavailable", "disabled"]
    spread_engine: Optional[str] = None
    optimizers: List[str]
    user_store_schema: Optional[int] = None
    state_digest: Optional[str] = None
    graph_metrics: Optional[Literal["cache", "computed", "computed-uncached"]] = None
    worker_pid: int


class DatasetMetadataResponse(ResponseModel):
    schema_version: str
    dataset_version: str
    fingerprint: str
    fingerprint_verified: bool
    num_nodes: int
    num_edges: int
    generation_seed: Optional[int] = None
    generated_at: Optional[str] = None
    validation_status: str
    validation_failed: List[str]
    validation_warnings: List[str]
    synthetic: bool
    edge_semantics: str


class ValidationCheck(ResponseModel):
    name: str
    status: Literal["pass", "warn", "fail", "info"]
    detail: str
    value: Any = None


class ValidationReportResponse(ResponseModel):
    status: str
    failed: List[str]
    warnings: List[str]
    checks: List[ValidationCheck]


class DegreeStats(ResponseModel):
    mean: float
    std: float
    min: float
    p25: float
    median: float
    p75: float
    max: float
    histogram: Dict[str, int]
    zero: Optional[int] = None


class GraphStatsResponse(ResponseModel):
    dataset_version: str
    num_nodes: int
    num_edges: int
    density: float
    reciprocity: float
    is_dag: bool
    share_edges_low_to_high_id: float
    isolated_nodes: int
    in_degree: DegreeStats
    out_degree: DegreeStats
    weakly_connected_components: Dict[str, float]
    strongly_connected_components: Dict[str, float]
    edge_probability: Dict[str, float]
    cost: Dict[str, Optional[float]]
    industry_distribution: Dict[str, int]
    niche_distribution: Dict[str, int]
    platform_distribution: Dict[str, int]


class TaxonomyResponse(ResponseModel):
    niches: List[str]
    industries: List[str]
    platforms: List[str]
    industry_niches: Dict[str, List[str]]


class EngineInfoResponse(ResponseModel):
    engine_version: str
    nodes: int
    edges: int
    eligible_node_count: int
    dataset_hash: str
    probability_model: ProbabilityModelInfo
    edge_probability_mean: float
    optimizer_worlds: Dict[str, int]
    evaluation_worlds: Dict[str, int]
    cache: Dict[str, Any]


# ── analytics ─────────────────────────────────────────────────────────────
class NodeSummary(ResponseModel):
    influencer_id: str
    name: Optional[str] = None
    industry: Optional[str] = None
    niche: Optional[str] = None
    platform: Optional[str] = None
    followers: Optional[int] = None
    engagement_rate: Optional[float] = None
    cost_quote: Optional[float] = None
    account_active: Optional[bool] = None
    community_id: int
    in_degree: int
    out_degree: int
    out_strength: float
    pagerank: float
    betweenness: float
    degree_centrality: Optional[float] = None
    closeness: float
    influence_score: float
    expected_spread_singleton: Optional[float] = None


class RankingItem(NodeSummary):
    value: float
    position: int
    global_rank: int


class RankingResponse(ResponseModel):
    dataset_version: str
    config_hash: str
    rank_by: str
    order: Literal["asc", "desc"]
    page: int
    page_size: int
    total: int
    pages: int
    filters: Dict[str, Any]
    score_weights: Optional[Dict[str, float]] = None
    items: List[RankingItem]


class InfluenceScore(ResponseModel):
    score: float
    weights: Dict[str, float]
    contributions: Dict[str, float]
    normalized_inputs: Dict[str, float]
    raw_inputs: Dict[str, float]
    type: str


class SingletonSpread(ResponseModel):
    value: float
    simulation_count: int
    random_seed: int
    type: str


class NodeDetailsResponse(ResponseModel):
    dataset_version: str
    config_hash: str
    influencer_id: str
    name: Optional[str] = None
    industry: Optional[str] = None
    niche: Optional[str] = None
    platform: Optional[str] = None
    followers: Optional[int] = None
    engagement_rate: Optional[float] = None
    cost_quote: Optional[float] = None
    account_active: Optional[bool] = None
    community_id: int
    degree_metrics: Dict[str, float]
    weighted_strength: Dict[str, float]
    pagerank: float
    betweenness: float
    betweenness_unweighted: float
    closeness: float
    closeness_weighted: float
    influence_score: InfluenceScore
    expected_spread_singleton: Optional[SingletonSpread] = None
    rank: Dict[str, int]
    normalized: Dict[str, float]


class CompositionItem(ResponseModel):
    value: Optional[str] = None
    count: int
    share: float


class CommunitySummary(ResponseModel):
    community_id: int
    size: int
    active_members: int
    internal_edges: int
    edges_out_of_community: int
    edges_into_community: int
    top_industries: List[CompositionItem]
    top_niches: List[CompositionItem]
    top_platforms: List[CompositionItem]


class ComponentStats(ResponseModel):
    count: int
    largest: int
    largest_share: float


class CommunityDistribution(ResponseModel):
    communities: int
    largest: int
    smallest: int
    sizes_desc: List[int]
    histogram: Dict[str, int]


class CommunitiesResponse(ResponseModel):
    dataset_version: str
    modularity: float
    count: int
    distribution: CommunityDistribution
    page: int
    page_size: int
    items: List[CommunitySummary]
    metadata: Dict[str, Any]


class CommunityResponse(CommunitySummary):
    dataset_version: str
    modularity: float


class PagerankMethod(_OpenModel):
    graph: str
    weight: Optional[str] = None
    alpha: float
    tol: Optional[float] = None
    max_iter: Optional[int] = None
    dangling: Optional[str] = None
    normalization: str


class BetweennessMethod(_OpenModel):
    method: str
    k: Optional[int] = None
    seed: Optional[int] = None
    path_length: str
    normalization: str


class BetweennessInfo(_OpenModel):
    weighted: BetweennessMethod
    unweighted: Optional[BetweennessMethod] = None


class ClosenessMethod(_OpenModel):
    direction: str
    normalization: str
    weighted_distance: Optional[str] = None


class LouvainMethod(_OpenModel):
    seed: int
    resolution: float
    weighted: bool
    weight: Optional[str] = None
    modularity: float
    communities: int
    id_order: Optional[str] = None


class AnalyticsSummaryResponse(ResponseModel):
    dataset_version: str
    config: Dict[str, Any]
    config_hash: str
    computed_at: str
    nodes: int
    edges: int
    active_nodes: int
    timings_s: Dict[str, float]
    pagerank: PagerankMethod
    betweenness: BetweennessInfo
    closeness: ClosenessMethod
    louvain: LouvainMethod
    normalization: str
    influence_score: Dict[str, Any]
    expected_spread: Optional[Dict[str, Any]] = None


# ── graph topology ────────────────────────────────────────────────────────
class EdgeRecord(ResponseModel):
    source: str
    target: str
    activation_probability: float
    influence_probability: Optional[float] = None
    reciprocal: bool
    interaction_frequency: Optional[float] = None
    interaction_count: Optional[int] = None
    collaboration_count: Optional[int] = None
    response_rate: Optional[float] = None
    relationship_duration: Optional[int] = None
    relationship_type: Optional[str] = None
    last_interaction: Optional[int] = None
    audience_overlap: Optional[float] = None


class TopologyNode(NodeSummary):
    is_center: Optional[bool] = None


class TopologyMeta(ResponseModel):
    node_count: int
    edge_count: int
    weakly_connected_components: int
    edge_semantics: str
    dataset_version: str
    method: str
    hubs: Optional[List[str]] = None
    rank_by: Optional[str] = None
    center: Optional[str] = None
    radius: Optional[int] = None
    community_id: Optional[int] = None
    community_size: Optional[int] = None
    truncated: Optional[bool] = None


class SubgraphResponse(ResponseModel):
    nodes: List[TopologyNode]
    edges: List[EdgeRecord]
    meta: TopologyMeta


class SampleResponse(SubgraphResponse):
    total_graph_nodes: int
    total_graph_edges: int


class EgoResponse(SubgraphResponse):
    center_node: str
    total_neighbors: int
    center: NodeDetailsResponse
    incoming: List[EdgeRecord]
    outgoing: List[EdgeRecord]


class CommunitySubgraphResponse(SubgraphResponse):
    community: CommunitySummary


class NeighborItem(EdgeRecord):
    neighbor: NodeSummary


class NeighborPage(ResponseModel):
    total: int
    items: List[NeighborItem]


class NeighborsResponse(ResponseModel):
    influencer_id: str
    page: int
    page_size: int
    incoming: Optional[NeighborPage] = None
    outgoing: Optional[NeighborPage] = None


class EdgeDetailsResponse(ResponseModel):
    dataset_version: str
    edge: EdgeRecord
    reverse_edge: Optional[EdgeRecord] = None
    source: NodeSummary
    target: NodeSummary


# ── evaluation ────────────────────────────────────────────────────────────
class MonteCarloResponse(ResponseModel):
    seed_ids: List[str]
    expected_spread: float
    standard_deviation: float
    standard_error: float
    confidence_interval: List[float]
    confidence_level: float
    trial_percentile_interval: List[float]
    min_spread: int
    max_spread: int
    activated_node_count: int
    spread_percentage: float
    eligible_node_count: int
    simulation_count: int
    random_seed: int
    dataset_hash: str
    probability_model: ProbabilityModelInfo
    method: str
    cached: bool
    cascade_distribution: List[int]
    seed_followers_total: int


class MarginalGainResponse(ResponseModel):
    seed_ids: List[str]
    candidate_id: str
    spread_without: float
    spread_with: float
    marginal_gain: float
    simulation_count: int
    random_seed: int
    dataset_hash: str
    probability_model: ProbabilityModelInfo


# ── optimization ──────────────────────────────────────────────────────────
class SelectedInfluencer(ResponseModel):
    selection_order: int
    influencer_id: str
    name: Optional[str] = None
    industry: Optional[str] = None
    niche: Optional[str] = None
    platform: Optional[str] = None
    followers: Optional[int] = None
    cost: float
    remaining_budget_before: float
    remaining_budget_after: float
    expected_spread_before: float
    expected_spread_after: float
    marginal_gain: float
    selection_ratio: float
    community_id: int
    selection_reason: str
    locked: bool = False
    account_active: Optional[bool] = None
    pagerank: Optional[float] = None
    influence_score: Optional[float] = None


class EvaluationInfo(ResponseModel):
    simulation_count: int
    random_seed: int
    standard_deviation: float
    confidence_interval: List[float]
    eligible_node_count: int
    probability_model_hash: str
    evaluation_time_ms: float


class OptimizationResponse(ResponseModel):
    algorithm: str
    algorithm_name: str
    implementation_type: str
    classification: Literal["approximation", "heuristic"]
    approximation_guarantee: str
    budget: float
    selected_influencers: List[SelectedInfluencer]
    seed_ids: List[str]
    seed_count: int
    total_cost: float
    remaining_budget: float
    expected_ic_spread: float
    spread_percentage: float
    cost_per_activated_node: Optional[float] = None
    marginal_gain_history: List[float]
    execution_time_ms: float
    gain_evaluations: int
    optimizer_world_spread: float
    dataset_hash: str
    evaluation: EvaluationInfo
    seed_followers_total: int
    details: Dict[str, Any]
    message: Optional[str] = None
    deprecated_path: Optional[str] = None
    # True when this exact result was served from the Redis result cache; execution_time_ms
    # and evaluation.evaluation_time_ms then describe the original computation.
    cached: bool = False


class CompareResponse(ResponseModel):
    budget: float
    filters: Dict[str, Optional[str]]
    algorithms: List[str]
    ranking_by_expected_spread: List[str]
    methodology: Dict[str, Any]
    results: Dict[str, OptimizationResponse]
    # Optimizers that raised, with a generic message (details in the server log). They are not
    # ranked and have no result; the comparison is complete only when this is empty.
    failures: Dict[str, str] = {}
    execution_time_ms: float


class JobCreatedResponse(ResponseModel):
    job_id: str
    status: Literal["queued"]
    status_url: str
    campaign_id: Optional[str] = None
    run_id: Optional[str] = None
    retry_of: Optional[str] = None
    attempt: int = 1


class JobStatusResponse(ResponseModel):
    job_id: str
    kind: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    created_at: str
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    cancel_requested: bool
    error: Optional[str] = None
    campaign_id: Optional[str] = None
    retry_of: Optional[str] = None
    attempt: int = 1
    duration_s: Optional[float] = None
    result: Optional[CompareResponse] = None


class OptimizerInfo(ResponseModel):
    key: str
    name: str
    classification: str
    endpoint: str


# ── NLP (campaign relevance) ──────────────────────────────────────────────
class Capability(ResponseModel):
    available: bool
    reason: str


class NLPCapabilities(ResponseModel):
    keyword_relevance: Capability
    semantic_similarity: Capability
    sentiment: Capability


class TextInventoryItem(ResponseModel):
    category: str
    available: bool
    source: Optional[str] = None
    detail: str


class NicheTerms(ResponseModel):
    industry: str
    aliases: List[str]
    synonyms: List[str]


class NLPCapabilitiesResponse(ResponseModel):
    capabilities: NLPCapabilities
    text_inventory: List[TextInventoryItem]
    column_types: Dict[str, Dict[str, str]]
    vocabulary: Dict[str, Any]
    industries: Dict[str, List[str]]
    niches: Dict[str, NicheTerms]


class ParsedTerm(ResponseModel):
    term: str
    phrase: str
    kind: Literal["niche_exact", "niche_synonym", "industry", "partial_overlap"]
    target: str
    strength: float


class ParsedQueryInfo(ResponseModel):
    keywords: List[str]
    ignored_terms: List[str]
    unmatched_keywords: List[str]
    keyword_terms: List[ParsedTerm]
    resolved_niches: List[str]
    resolved_industries: List[str]
    campaign_text_supplied: bool
    campaign_text_terms: List[ParsedTerm]


class RelevanceItem(ResponseModel):
    rank: int
    influencer_id: str
    name: Optional[str] = None
    niche: str
    industry: str
    platform: Optional[str] = None
    followers: Optional[int] = None
    cost_quote: Optional[float] = None
    account_active: bool
    keyword_relevance_score: float
    semantic_similarity_score: Optional[float] = None
    sentiment_score: Optional[float] = None
    final_relevance_score: float
    score_breakdown: Dict[str, float]
    matched_keywords: List[str]
    unmatched_keywords: List[str]
    matched_text_terms: List[str]
    explanation: str
    tie_break_value: Optional[float] = None


class CampaignRelevanceResponse(ResponseModel):
    method: str
    query: ParsedQueryInfo
    component_weights: Dict[str, float]
    final_weights: Dict[str, float]
    min_score: float
    top_n: int
    active_only: bool
    tie_break: str
    total_scored: int
    excluded_inactive: int
    excluded_below_threshold: int
    total_matches: int
    items: List[RelevanceItem]
    capabilities: NLPCapabilities
    vocabulary_version: str
    dataset_version: str
    message: Optional[str] = None
    note: str


class CampaignRankingItem(RelevanceItem):
    expected_spread_singleton: float
    campaign_score: float


class CampaignRankingResponse(ResponseModel):
    method: str
    query: ParsedQueryInfo
    component_weights: Dict[str, float]
    min_score: float
    top_n: int
    total_matches: int
    excluded_below_threshold: int
    scoring: Dict[str, Any]
    items: List[CampaignRankingItem]
    capabilities: NLPCapabilities
    message: Optional[str] = None


# ── dashboard ─────────────────────────────────────────────────────────────
class DashboardNetwork(ResponseModel):
    num_nodes: int
    num_edges: int
    active_nodes: int
    density: float
    reciprocity: float
    isolated_nodes: int
    weakly_connected_components: ComponentStats
    strongly_connected_components: ComponentStats
    edge_probability: Dict[str, float]


class DashboardCommunities(ResponseModel):
    count: int
    modularity: float
    distribution: CommunityDistribution


class DashboardAnalytics(ResponseModel):
    config_hash: str
    computed_at: Optional[str] = None
    score_weights: Dict[str, float]
    influence_score_type: str


class DashboardResponse(ResponseModel):
    dataset: DatasetMetadataResponse
    network: DashboardNetwork
    top_influencers: List[NodeSummary]
    communities: DashboardCommunities
    top_communities: List[CommunitySummary]
    optimizers: List[OptimizerInfo]
    analytics: DashboardAnalytics


# ── campaigns (Phase 10) ────────────────────────────────────────────────────
class CampaignConfig(ResponseModel):
    niche_filter: Optional[str] = None
    industry_filter: Optional[str] = None
    max_seeds: Optional[int] = None
    active_only: bool = True
    locked_seed_ids: List[str] = []
    keywords: List[str] = []
    algorithm: str


class PortfolioMember(ResponseModel):
    influencer_id: str
    name: Optional[str] = None
    industry: Optional[str] = None
    niche: Optional[str] = None
    cost: float


class CampaignRunSummary(ResponseModel):
    run_id: str
    kind: Literal["optimization", "simulation", "comparison", "relevance"]
    algorithm: Optional[str] = None
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    job_id: Optional[str] = None
    created_at: str
    finished_at: Optional[str] = None
    error: Optional[str] = None
    budget: Optional[float] = None
    seed_ids: List[str] = []
    seed_count: Optional[int] = None
    total_cost: Optional[float] = None
    expected_spread: Optional[float] = None
    confidence_interval: Optional[List[float]] = None
    simulation_count: Optional[int] = None
    random_seed: Optional[int] = None
    leader: Optional[str] = None
    total_matches: Optional[int] = None
    dataset_version: Optional[str] = None


class CampaignSummary(ResponseModel):
    campaign_id: str
    name: str
    description: Optional[str] = None
    budget: float
    algorithm: str
    portfolio_size: int
    run_count: int
    created_at: str
    updated_at: str


class CampaignDetail(ResponseModel):
    campaign_id: str
    owner: str
    name: str
    description: Optional[str] = None
    budget: float
    config: CampaignConfig
    portfolio: List[PortfolioMember]
    portfolio_total_cost: float
    portfolio_run_id: Optional[str] = None
    created_at: str
    updated_at: str
    recent_runs: List[CampaignRunSummary]


class CampaignListResponse(ResponseModel):
    count: int
    items: List[CampaignSummary]


class CampaignRunListResponse(ResponseModel):
    campaign_id: str
    count: int
    items: List[CampaignRunSummary]


class CampaignRunResponse(ResponseModel):
    """One persisted run; exactly one of the result fields is set for a completed run."""
    campaign_id: str
    run: CampaignRunSummary
    optimization: Optional[OptimizationResponse] = None
    simulation: Optional[MonteCarloResponse] = None
    relevance: Optional[CampaignRelevanceResponse] = None
    comparison: Optional[CompareResponse] = None


class CampaignDeletedResponse(ResponseModel):
    campaign_id: str
    deleted: bool


class JobSummary(ResponseModel):
    job_id: str
    kind: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    campaign_id: Optional[str] = None
    retry_of: Optional[str] = None
    attempt: int = 1
    created_at: str
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_s: Optional[float] = None
    error: Optional[str] = None


class JobListResponse(ResponseModel):
    count: int
    items: List[JobSummary]


# ── cache observability ──────────────────────────────────────────────────
class CacheHealthResponse(ResponseModel):
    enabled: bool  # REDIS_ENABLED
    status: Literal["disabled", "connected", "unavailable"]
    ping_ms: Optional[float] = None
    metrics_cache: Dict[str, Any]  # graph metrics: versioned disk cache + in-memory store


class CacheStatsResponse(ResponseModel):
    health: CacheHealthResponse
    optimizer_results: Dict[str, Any]
    spread_results: Dict[str, Any]
    configuration: Dict[str, Any]


class CacheInvalidateResponse(ResponseModel):
    scope: str
    deleted: Dict[str, Optional[int]]  # None: Redis failed for that scope
    redis: Literal["disabled", "connected", "unavailable"]
