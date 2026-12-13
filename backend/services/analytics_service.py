"""Centrality, rankings, communities and node details (reads the AnalyticsStore)."""
from __future__ import annotations

from typing import Optional

from graphiq_analytics import parse_weights
from models.responses import (
    AnalyticsSummaryResponse,
    CommunitiesResponse,
    CommunityResponse,
    NodeDetailsResponse,
    RankingResponse,
)
from state import AppState

from .errors import InvalidInput, NotFound


def weights(spec: Optional[str]):
    try:
        return parse_weights(spec)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from exc


def require_node(state: AppState, node_id: str) -> None:
    if node_id not in state.analytics.raw:
        raise NotFound(f"Influencer '{node_id}' not found.")


def summary(state: AppState) -> AnalyticsSummaryResponse:
    return AnalyticsSummaryResponse(**state.analytics.metadata())


def node_details(state: AppState, node_id: str, score_weights: Optional[str] = None) -> NodeDetailsResponse:
    require_node(state, node_id)
    a = state.analytics
    return NodeDetailsResponse(dataset_version=a.dataset_version, config_hash=a.cfg.config_hash,
                               **a.node_object(node_id, weights(score_weights)))


def rankings(state: AppState, rank_by: str, order: str, page: int, page_size: int, active_only: bool,
             industry: Optional[str], niche: Optional[str], community_id: Optional[int],
             score_weights: Optional[str], search: Optional[str] = None, min_cost: Optional[float] = None,
             max_cost: Optional[float] = None, min_influence_score: Optional[float] = None) -> RankingResponse:
    from .dataset_service import check_filters

    check_filters(state, niche, industry)
    a = state.analytics
    if community_id is not None and community_id not in a.community_info:
        raise InvalidInput(f"Unknown community_id {community_id}.")
    try:
        out = a.ranking(rank_by, order, page, page_size, active_only, industry, niche, community_id,
                        weights(score_weights), search=search, min_cost=min_cost, max_cost=max_cost,
                        min_influence_score=min_influence_score)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from exc
    return RankingResponse(dataset_version=a.dataset_version, config_hash=a.cfg.config_hash, **out)


def communities(state: AppState, page: int, page_size: int) -> CommunitiesResponse:
    a = state.analytics
    return CommunitiesResponse(dataset_version=a.dataset_version, **a.communities(page, page_size))


def community(state: AppState, community_id: int) -> CommunityResponse:
    a = state.analytics
    if community_id not in a.community_info:
        raise NotFound(f"Community {community_id} not found.")
    return CommunityResponse(dataset_version=a.dataset_version, modularity=round(a.modularity, 6),
                             **a.community_info[community_id])
