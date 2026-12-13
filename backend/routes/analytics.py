from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query

from graphiq_analytics import RANK_KEYS
from models.responses import (
    AnalyticsSummaryResponse,
    CommunitiesResponse,
    CommunityResponse,
    NodeDetailsResponse,
    RankingResponse,
)
from services import analytics_service
from state import AppState, graph_state

from .deps import AUTHED, R404, R422, current_username

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])
WEIGHTS_HELP = "metric:weight list summing to 1, e.g. pagerank:0.5,betweenness:0.3,out_degree:0.2"


@router.get("/summary", response_model=AnalyticsSummaryResponse, responses=AUTHED)
def summary(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Calculation metadata: methods, configuration, timings, modularity."""
    return analytics_service.summary(state)


@router.get("/nodes/{node_id}", response_model=NodeDetailsResponse, responses={**AUTHED, **R404, **R422})
def node(node_id: str, score_weights: Optional[str] = Query(default=None, description=WEIGHTS_HELP),
         _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Node details: centrality metrics, influence score with contributions, ranks."""
    return analytics_service.node_details(state, node_id, score_weights)


@router.get("/rankings", response_model=RankingResponse, responses={**AUTHED, **R422})
def rankings(rank_by: str = Query(default="influence_score", description=f"one of {sorted(RANK_KEYS)}"),
             order: Literal["asc", "desc"] = "desc",
             page: int = Query(default=1, ge=1),
             page_size: int = Query(default=50, ge=1, le=200),
             active_only: bool = True,
             industry: Optional[str] = Query(default=None, max_length=100),
             niche: Optional[str] = Query(default=None, max_length=100),
             community_id: Optional[int] = Query(default=None, ge=0),
             score_weights: Optional[str] = Query(default=None, description=WEIGHTS_HELP),
             search: Optional[str] = Query(default=None, max_length=100,
                                           description="case-insensitive substring of the creator id or name"),
             min_cost: Optional[float] = Query(default=None, ge=0, description="minimum cost_quote (INR)"),
             max_cost: Optional[float] = Query(default=None, ge=0, description="maximum cost_quote (INR)"),
             min_influence_score: Optional[float] = Query(default=None, ge=0, le=1,
                                                          description="minimum influence score (0-1)"),
             _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return analytics_service.rankings(state, rank_by, order, page, page_size, active_only, industry, niche,
                                      community_id, score_weights, search, min_cost, max_cost,
                                      min_influence_score)


@router.get("/communities", response_model=CommunitiesResponse, responses={**AUTHED, **R422})
def communities(page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=200),
                _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Louvain communities: modularity, size distribution, member composition (numeric ids only)."""
    return analytics_service.communities(state, page, page_size)


@router.get("/communities/{community_id}", response_model=CommunityResponse, responses={**AUTHED, **R404})
def community(community_id: int, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return analytics_service.community(state, community_id)
