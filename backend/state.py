"""
Per-process application state, stored on ``app.state.graphiq`` and filled
once by the lifespan handler. Route handlers reach it through FastAPI
dependencies; nothing is kept in module globals.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional

from fastapi import Request

from config import Settings
from services.errors import ServiceUnavailable


@dataclass
class AppState:
    settings: Settings
    users: Any = None  # database.UserRepository
    redis: Any = None
    result_cache: Any = None  # services.result_cache.ResultCache (optimizer results)
    user_snapshot: Any = None  # database.snapshot.UserStoreSnapshot (durable user store copy)
    bundle: Any = None  # graphiq_data.DatasetBundle
    engine: Any = None  # graphiq_engine.SpreadEngine
    analytics: Any = None  # graphiq_analytics.AnalyticsStore
    opt: Any = None  # graphiq_opt.OptContext
    jobs: Any = None  # services.optimization_service.JobRunner
    nlp: Any = None  # graphiq_nlp.RelevanceEngine
    nlp_inventory: Any = None  # list of text-inventory rows
    nlp_error: Optional[str] = None
    graph_error: Optional[str] = None
    state_digest: Optional[str] = None
    metrics_source: Optional[str] = None  # cache | computed | computed-uncached
    metrics_key: Optional[str] = None
    started_at: float = field(default_factory=time.time)

    @property
    def graph_loaded(self) -> bool:
        return self.bundle is not None and self.engine is not None and self.analytics is not None

    def require_graph(self) -> "AppState":
        if not self.graph_loaded:
            raise ServiceUnavailable(f"Graph not loaded: {self.graph_error or 'startup incomplete'}")
        return self


def get_state(request: Request) -> AppState:
    return request.app.state.graphiq


def graph_state(request: Request) -> AppState:
    return get_state(request).require_graph()
