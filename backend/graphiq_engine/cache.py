"""
Optional Redis cache for spread evaluations.

Keys (built by SpreadEngine.cache_key) contain the engine version, the
dataset fingerprint, the probability-model hash, the method, the simulation
count, the random seed and a hash of the sorted seed ids. A change to the
graph or the probability configuration therefore changes every key, so stale
results can never be served. Any Redis error is logged once and the engine
carries on without the cache.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

log = logging.getLogger("graphiq.spread_cache")


MIN_TTL, MAX_TTL = 60, 7 * 24 * 3600


class SpreadCache:
    def __init__(self, client, ttl_seconds: int = 3600, namespace: str = ""):
        self.client = client
        # Every entry expires: TTL is clamped to [1 min, 7 days] whatever the configuration says.
        self.ttl = max(MIN_TTL, min(MAX_TTL, int(ttl_seconds)))
        # Optional extra prefix so several deployments can share one Redis.
        self.namespace = f"{namespace.rstrip(':')}:" if namespace else ""
        self.errors = 0
        self.hits = 0
        self.misses = 0

    def _fail(self, op: str, exc: Exception) -> None:
        self.errors += 1
        if self.errors == 1 or self.errors % 100 == 0:
            log.warning("Redis %s failed (%s); continuing without cache", op, exc)

    def get(self, key: str) -> Optional[dict]:
        if self.client is None:
            return None
        try:
            raw = self.client.get(self.namespace + key)
        except Exception as exc:  # noqa: BLE001 - any Redis/network error
            self._fail("get", exc)
            return None
        if raw is None:
            self.misses += 1
            return None
        try:
            self.hits += 1
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    def set(self, key: str, value: dict) -> None:
        if self.client is None:
            return
        try:
            self.client.setex(self.namespace + key, self.ttl, json.dumps(value))
        except Exception as exc:  # noqa: BLE001
            self._fail("set", exc)

    def stats(self) -> dict:
        return {"enabled": self.client is not None, "ttl_seconds": self.ttl, "namespace": self.namespace,
                "hits": self.hits, "misses": self.misses, "errors": self.errors}
