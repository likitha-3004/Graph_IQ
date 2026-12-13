from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query

from config import MAX_RESULT_LIMIT
from models.responses import (
    CommunitySubgraphResponse,
    EdgeDetailsResponse,
    EgoResponse,
    NeighborsResponse,
    SampleResponse,
)
from services import graph_service
from state import AppState, graph_state

from .deps import AUTHED, R404, R422, current_username

router = APIRouter(prefix="/api/v1/graph", tags=["Graph"])


@router.get("/sample", response_model=SampleResponse, responses={**AUTHED, **R422})
def sample(max_nodes: int = Query(default=120, ge=1, le=MAX_RESULT_LIMIT),
           hubs: int = Query(default=5, ge=1, le=50),
           rank_by: str = "influence_score",
           community_id: Optional[int] = Query(default=None, ge=0),
           industry: Optional[str] = Query(default=None, max_length=100),
           niche: Optional[str] = Query(default=None, max_length=100),
           _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Real subgraph grown best-first from the top hubs along their most probable edges."""
    return graph_service.sample(state, max_nodes, hubs, rank_by, community_id, industry, niche)


@router.get("/ego/{node_id}", response_model=EgoResponse, responses={**AUTHED, **R404, **R422})
def ego(node_id: str, radius: int = Query(default=1, ge=1, le=3),
        max_nodes: int = Query(default=60, ge=2, le=MAX_RESULT_LIMIT),
        direction: Literal["both", "out", "in"] = "both",
        _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return graph_service.ego(state, node_id, radius, max_nodes, direction)


@router.get("/community/{community_id}", response_model=CommunitySubgraphResponse, responses={**AUTHED, **R404, **R422})
def community(community_id: int, max_nodes: int = Query(default=150, ge=1, le=MAX_RESULT_LIMIT),
              _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return graph_service.community_subgraph(state, community_id, max_nodes)


@router.get("/neighbors/{node_id}", response_model=NeighborsResponse, responses={**AUTHED, **R404, **R422})
def neighbors(node_id: str, direction: Literal["both", "out", "in"] = "both",
              page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=200),
              _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return graph_service.neighbors(state, node_id, direction, page, page_size)


@router.get("/edges/{source}/{target}", response_model=EdgeDetailsResponse, responses={**AUTHED, **R404})
def edge(source: str, target: str, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Edge details (direction source -> target: target follows source) and its reverse, if any."""
    return graph_service.edge_details(state, source, target)
