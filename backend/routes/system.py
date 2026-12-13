import os
import time

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from config import API_VERSION
from models.requests import ALGORITHM_KEYS
from models.responses import (
    DatasetMetadataResponse,
    EngineInfoResponse,
    GraphStatsResponse,
    HealthResponse,
    ReadinessResponse,
    TaxonomyResponse,
    ValidationReportResponse,
)
from services import dataset_service, propagation_service
from state import AppState, get_state, graph_state
from utils.cache import redis_alive

from .deps import AUTHED, current_username

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
def health(state: AppState = Depends(get_state)):
    """Liveness (public): the process is up. `graph_loaded` says whether graph endpoints can answer."""
    return HealthResponse(status="ok", version=API_VERSION, graph_loaded=state.graph_loaded,
                          uptime_s=round(time.time() - state.started_at, 1))


@router.get("/ready", response_model=ReadinessResponse,
            responses={503: {"model": ReadinessResponse, "description": "Not ready (body says why)"}})
def ready(state: AppState = Depends(get_state)):
    """Readiness (public): graph loaded and validated, user store reachable. 503 otherwise."""
    alive = redis_alive(state.redis)
    redis = "disabled" if not state.settings.redis_enabled else ("connected" if alive else "unavailable")
    user_ok = state.users.ping() if state.users else False
    try:
        schema = state.users.schema_version() if user_ok else None
    except Exception:  # noqa: BLE001
        schema = None
    body = ReadinessResponse(
        ready=state.graph_loaded and user_ok, graph_loaded=state.graph_loaded, graph_error=state.graph_error,
        dataset_version=state.bundle.dataset_version if state.bundle else None,
        data_validation_status=state.bundle.validation.status if state.bundle else None,
        user_store=user_ok, redis=redis,
        spread_engine=state.engine.info()["engine_version"] if state.engine else None,
        optimizers=ALGORITHM_KEYS, user_store_schema=schema, state_digest=state.state_digest,
        graph_metrics=state.metrics_source, worker_pid=os.getpid())
    return body if body.ready else JSONResponse(status_code=503, content=body.model_dump())


@router.get("/api/v1/dataset/metadata", response_model=DatasetMetadataResponse, tags=["Dataset"], responses=AUTHED)
def dataset_metadata(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return dataset_service.metadata(state)


@router.get("/api/v1/dataset/validation", response_model=ValidationReportResponse, tags=["Dataset"], responses=AUTHED)
def dataset_validation(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return dataset_service.validation(state)


@router.get("/api/v1/graph/stats", response_model=GraphStatsResponse, tags=["Dashboard"], responses=AUTHED)
def graph_stats(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Network statistics of the validated graph."""
    return dataset_service.graph_stats(state)


@router.get("/api/v1/niches", response_model=TaxonomyResponse, tags=["Dataset"], responses=AUTHED)
def niches(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Niches, industries and platforms present in the dataset (valid filter values)."""
    return dataset_service.taxonomy(state)


@router.get("/api/v1/engine/info", response_model=EngineInfoResponse, tags=["Evaluation"], responses=AUTHED)
def engine_info(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    return propagation_service.engine_info(state)
