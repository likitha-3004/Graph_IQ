"""Cache health, statistics and invalidation (no credentials or cache contents are exposed)."""
from __future__ import annotations

import time

from models.responses import CacheHealthResponse, CacheInvalidateResponse, CacheStatsResponse
from state import AppState
from utils.logging import get_logger

log = get_logger("cache")


def health(state: AppState) -> CacheHealthResponse:
    s = state.settings
    status, ping_ms = "disabled", None
    if s.redis_enabled:
        status = "unavailable"
        if state.redis is not None:
            t = time.perf_counter()
            try:
                if state.redis.ping():
                    status, ping_ms = "connected", round((time.perf_counter() - t) * 1000, 3)
            except Exception:  # noqa: BLE001 - reported as unavailable, nothing else
                pass
    return CacheHealthResponse(
        enabled=s.redis_enabled, status=status, ping_ms=ping_ms,
        metrics_cache={"enabled": s.metrics_cache_enabled, "store": "versioned disk cache + in-memory graph state",
                       "source_at_startup": state.metrics_source})


def stats(state: AppState) -> CacheStatsResponse:
    s = state.settings
    rc = state.result_cache
    spread = state.engine.cache.stats() if state.engine is not None and state.engine.cache is not None else {"enabled": False}
    return CacheStatsResponse(
        health=health(state),
        optimizer_results=rc.stats() if rc is not None else {"enabled": False},
        spread_results=spread,
        configuration={"optimizer_cache_ttl_s": s.optimizer_cache_ttl, "spread_cache_ttl_s": s.spread_cache_ttl,
                       "cache_lock_ttl_s": s.cache_lock_ttl_s, "cache_lock_wait_s": s.cache_lock_wait_s,
                       "redis_timeout_s": s.redis_timeout_s, "key_prefix": s.redis_key_prefix,
                       "dataset_hash": state.engine.dataset_hash if state.engine is not None else None,
                       "user_store_backup": state.user_snapshot.stats() if state.user_snapshot is not None
                       else {"enabled": False}},
    )


def invalidate(state: AppState, scope: str, actor: str) -> CacheInvalidateResponse:
    """Delete GraphIQ cache entries by scope with SCAN + UNLINK (never FLUSHDB).
    Graph metrics are not stored in Redis; they are versioned by dataset and
    configuration and rebuilt by restarting with a changed dataset."""
    rc = state.result_cache
    deleted = {}
    if scope in ("optimizer", "all"):
        deleted["optimizer"] = rc.invalidate("optimizer") if rc is not None else 0
    if scope in ("spread", "all"):
        ns = state.engine.cache.namespace if state.engine is not None and state.engine.cache is not None else ""
        deleted["spread"] = rc.invalidate_pattern(f"{ns}graphiq:spread:*") if rc is not None else 0
    h = health(state)
    log.info("cache invalidation by %s: scope=%s deleted=%s", actor, scope, deleted)
    return CacheInvalidateResponse(scope=scope, deleted=deleted, redis=h.status)
