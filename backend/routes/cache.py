from fastapi import APIRouter, Depends

from models.responses import CacheHealthResponse, CacheStatsResponse
from services import cache_service
from state import AppState, get_state, graph_state

from .deps import AUTHED, current_username

router = APIRouter(prefix="/api/v1/cache", tags=["System"])


@router.get("/health", response_model=CacheHealthResponse, responses=AUTHED)
def cache_health(_u: str = Depends(current_username), state: AppState = Depends(get_state)):
    """Redis status for the result caches (disabled, connected or unavailable) and the
    graph-metrics cache source. No connection details are returned."""
    return cache_service.health(state)


@router.get("/stats", response_model=CacheStatsResponse, responses=AUTHED)
def cache_stats(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Per-worker cache counters: requests, hits, misses, hit ratio, bypasses, errors by
    category (connection, serialization, invalidation, lock), Redis latency, single-flight
    waits and the computation time saved by hits. Counters reset when the worker restarts."""
    return cache_service.stats(state)
