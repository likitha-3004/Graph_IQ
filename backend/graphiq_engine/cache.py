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
import time
from collections import deque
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
        self.errors = 0  # connection/timeout errors plus serialization errors (total)
        self.serialization_errors = 0
        self.hits = 0
        self.misses = 0
        self.bypassed = 0
        self._latency = deque(maxlen=2000)  # ms per Redis round trip

    def _fail(self, op: str, exc: Exception) -> None:
        self.errors += 1
        if self.errors == 1 or self.errors % 100 == 0:
            log.warning("Redis %s failed (%s); continuing without cache", op, type(exc).__name__)

    def get(self, key: str) -> Optional[dict]:
        """A decoded entry (hit) or None. An unreadable entry counts as a
        serialization error and a miss, never as a hit."""
        if self.client is None:
            return None
        t = time.perf_counter()
        try:
            raw = self.client.get(self.namespace + key)
        except Exception as exc:  # noqa: BLE001 - any Redis/network error
            self._fail("get", exc)
            return None
        finally:
            self._latency.append((time.perf_counter() - t) * 1000)
        if raw is None:
            self.misses += 1
            return None
        try:
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise ValueError("cached spread entry is not an object")
        except (TypeError, ValueError) as exc:
            self.serialization_errors += 1
            self.misses += 1
            self._fail("decode", exc)
            return None
        self.hits += 1
        return value

    def set(self, key: str, value: dict) -> None:
        if self.client is None:
            return
        t = time.perf_counter()
        try:
            self.client.setex(self.namespace + key, self.ttl, json.dumps(value))
        except Exception as exc:  # noqa: BLE001
            self._fail("set", exc)
        finally:
            self._latency.append((time.perf_counter() - t) * 1000)

    def stats(self) -> dict:
        lat = sorted(self._latency)
        lookups = self.hits + self.misses
        return {"enabled": self.client is not None, "ttl_seconds": self.ttl, "namespace": self.namespace,
                "hits": self.hits, "misses": self.misses, "bypassed": self.bypassed, "errors": self.errors,
                "serialization_errors": self.serialization_errors,
                "hit_ratio": round(self.hits / lookups, 4) if lookups else None,
                "redis_latency_ms": {"samples": len(lat),
                                     "p50": round(lat[len(lat) // 2], 3) if lat else None,
                                     "p95": round(lat[min(len(lat) - 1, int(0.95 * len(lat)))], 3) if lat else None}}
