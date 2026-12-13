"""
Redis cache for deterministic, expensive results (optimizer portfolios).

What is cached and why
----------------------
The graph, PageRank, betweenness, closeness and Louvain are computed once per
worker at startup, kept in memory and persisted by the versioned metrics
cache (graphiq_analytics.metrics_cache), so their endpoints answer in a few
milliseconds and gain nothing from Redis. Monte Carlo spread results are
cached by graphiq_engine.SpreadCache. What remained uncached were the
optimizers: an identical request recomputed the portfolio every time
(CELF ~0.35 s, greedy ~7.5 s, a full comparison ~8 s). Their output is a
deterministic function of the request, the dataset, the probability model,
the optimizer and evaluation worlds (fixed simulation counts and seeds) and
the code, so a stored result is the result a recomputation would produce.

Keys (see ``key``)
------------------
    <prefix>:v1:<kind>:<dataset fingerprint>:<probability-model hash>:
        <engine version>:<code hash>:<label>:<sha256 of the canonical inputs>

Every input that can change the output is part of the key; a new dataset,
probability model, engine version or code version therefore selects a new
namespace and old entries are never read again (they expire by TTL). Values
are JSON envelopes ``{"v", "computed_at", "compute_ms", "value"}``.

Failure model
-------------
Redis is optional. Without a client every call is a pass-through to the
computation. A connection error, a timeout or an undecodable entry is counted
under its own error category and treated as a miss: the result is computed,
never fabricated, and an error is never reported as a hit.

Single flight
-------------
Concurrent identical requests compute once: threads of one worker serialise on
an in-process per-key lock, and workers coordinate through a Redis lock
(``SET key NX PX`` with a random owner token, released only by its owner via
compare-and-delete). Waiters poll for the result; if the owner fails or the
wait exceeds ``lock_wait_s`` they compute themselves, so no request can be
blocked permanently and a crashed owner's lock expires after ``lock_ttl_s``.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import secrets
import threading
import time
from collections import deque
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

log = logging.getLogger("graphiq.result_cache")

SCHEMA = "v1"
MIN_TTL, MAX_TTL = 60, 7 * 24 * 3600

# Compare-and-delete: release a lock only if this caller still owns it.
_RELEASE = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"


# ── serialization ─────────────────────────────────────────────────────────
def _default(o: Any):
    """JSON fallback for values json cannot encode natively (NumPy scalars and
    arrays, sets, dates). Anything else is a serialization failure."""
    try:
        import numpy as np
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:  # pragma: no cover - numpy is a hard dependency
        pass
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    raise TypeError(f"not JSON serializable: {type(o).__name__}")


def dumps(value: Any) -> str:
    # allow_nan=False: NaN/inf would not round-trip as valid JSON.
    return json.dumps(value, default=_default, separators=(",", ":"), sort_keys=True, allow_nan=False)


def canonical_hash(inputs: Dict[str, Any]) -> str:
    """Deterministic digest of the inputs (key order and whitespace do not matter)."""
    return hashlib.sha256(dumps(inputs).encode()).hexdigest()[:32]


def source_hash(paths) -> str:
    """Digest of source files whose logic determines cached results, so a code
    change selects a new cache namespace without a manual version bump."""
    h = hashlib.sha256()
    for p in sorted(Path(x) for x in paths):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:12]


# ── cache ─────────────────────────────────────────────────────────────────
class ResultCache:
    def __init__(self, client, prefix: str = "graphiq", ttl_seconds: int = 900,
                 lock_ttl_s: int = 300, lock_wait_s: float = 120.0, poll_s: float = 0.05):
        self.client = client
        self.prefix = (prefix or "graphiq").rstrip(":")
        self.ttl = max(MIN_TTL, min(MAX_TTL, int(ttl_seconds)))
        self.lock_ttl_ms = int(max(5, lock_ttl_s) * 1000)
        self.lock_wait_s = max(0.0, float(lock_wait_s))
        self.poll_s = poll_s
        self._stats_lock = threading.Lock()
        self._key_locks: Dict[str, list] = {}  # key -> [Lock, users]
        self._key_locks_guard = threading.Lock()
        self._latency = deque(maxlen=2000)  # ms per Redis round trip
        self.counts = {"requests": 0, "hits": 0, "misses": 0, "bypassed": 0, "stores": 0,
                       "single_flight_waits": 0, "single_flight_hits": 0, "invalidations": 0,
                       "keys_invalidated": 0}
        self.errors = {"connection": 0, "serialization": 0, "invalidation": 0, "lock": 0}
        self.compute_ms_total = 0.0
        self.saved_ms_total = 0.0

    # ── helpers ───────────────────────────────────────────────────────────
    @property
    def enabled(self) -> bool:
        return self.client is not None

    def key(self, kind: str, *, dataset: str, model: str, engine: str, code: str, label: str,
            inputs: Dict[str, Any]) -> str:
        return (f"{self.prefix}:{SCHEMA}:{kind}:{dataset}:{model}:{engine}:{code}:{label}:"
                f"{canonical_hash(inputs)}")

    def _count(self, name: str, n: int = 1) -> None:
        with self._stats_lock:
            self.counts[name] += n

    def _error(self, kind: str, op: str, exc: BaseException) -> None:
        with self._stats_lock:
            self.errors[kind] += 1
            n = self.errors[kind]
        if n == 1 or n % 100 == 0:  # never logs credentials: only the exception type and message
            log.warning("result cache %s %s error (%s: %s); computing without the cache",
                        op, kind, type(exc).__name__, exc)

    def _timed(self, fn, *args):
        t = time.perf_counter()
        try:
            return fn(*args)
        finally:
            self._latency.append((time.perf_counter() - t) * 1000)

    # ── primitives ───────────────────────────────────────────────────────
    def get(self, key: str) -> Tuple[str, Optional[dict]]:
        """("hit", envelope) | ("miss", None) | ("error", None) | ("disabled", None).
        An error is never a hit."""
        if self.client is None:
            return "disabled", None
        try:
            raw = self._timed(self.client.get, key)
        except Exception as exc:  # noqa: BLE001 - any Redis/network error
            self._error("connection", "get", exc)
            return "error", None
        if raw is None:
            return "miss", None
        try:
            env = json.loads(raw)
            if not isinstance(env, dict) or env.get("v") != 1 or "value" not in env:
                raise ValueError("unexpected envelope")
            return "hit", env
        except (TypeError, ValueError) as exc:
            self._error("serialization", "decode", exc)
            return "error", None

    def set(self, key: str, value: Any, compute_ms: float, ttl: Optional[int] = None) -> bool:
        if self.client is None:
            return False
        try:
            payload = dumps({"v": 1, "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "compute_ms": round(float(compute_ms), 2), "value": value})
        except (TypeError, ValueError) as exc:
            self._error("serialization", "encode", exc)
            return False
        try:
            self._timed(self.client.setex, key, int(ttl or self.ttl), payload)
            self._count("stores")
            return True
        except Exception as exc:  # noqa: BLE001
            self._error("connection", "set", exc)
            return False

    def delete(self, key: str) -> bool:
        if self.client is None:
            return False
        try:
            return bool(self._timed(self.client.delete, key))
        except Exception as exc:  # noqa: BLE001
            self._error("invalidation", "delete", exc)
            return False

    def invalidate(self, kind: Optional[str] = None) -> Optional[int]:
        """Delete this cache's keys (all kinds, or one kind). Only keys under
        ``<prefix>:v1:`` are touched; the database is never flushed."""
        return self.invalidate_pattern(f"{self.prefix}:{SCHEMA}:{kind + ':' if kind else ''}*")

    def invalidate_pattern(self, pattern: str) -> Optional[int]:
        """Delete keys matching a GraphIQ pattern with SCAN + UNLINK (never
        KEYS or FLUSHDB). Returns the number deleted, or None if Redis failed."""
        if self.client is None:
            return 0
        if not pattern.startswith(self.prefix + ":") and ":graphiq:" not in pattern and not pattern.startswith("graphiq:"):
            raise ValueError("refusing to invalidate keys outside the GraphIQ namespace")
        deleted = 0
        try:
            batch = []
            for k in self.client.scan_iter(match=pattern, count=500):
                if k.endswith(":lock"):
                    continue  # an in-flight computation owns it; it expires by itself
                batch.append(k)
                if len(batch) >= 500:
                    deleted += self.client.unlink(*batch)
                    batch = []
            if batch:
                deleted += self.client.unlink(*batch)
        except Exception as exc:  # noqa: BLE001
            self._error("invalidation", "invalidate", exc)
            return None
        self._count("invalidations")
        self._count("keys_invalidated", deleted)
        log.info("result cache invalidated %d key(s) matching %s", deleted, pattern)
        return deleted

    # ── locking ──────────────────────────────────────────────────────────
    def _local_lock(self, key: str):
        with self._key_locks_guard:
            ent = self._key_locks.setdefault(key, [threading.Lock(), 0])
            ent[1] += 1
        return ent

    def _release_local(self, key: str, ent) -> None:
        with self._key_locks_guard:
            ent[1] -= 1
            if ent[1] == 0:
                self._key_locks.pop(key, None)

    def _acquire_remote(self, lock_key: str, token: str) -> Optional[bool]:
        """True = acquired, False = held by another worker, None = Redis failed."""
        try:
            return bool(self.client.set(lock_key, token, nx=True, px=self.lock_ttl_ms))
        except Exception as exc:  # noqa: BLE001
            self._error("lock", "acquire", exc)
            return None

    def _release_remote(self, lock_key: str, token: str) -> None:
        try:
            self.client.eval(_RELEASE, 1, lock_key, token)
        except Exception as exc:  # noqa: BLE001 - the lock still expires by its TTL
            self._error("lock", "release", exc)

    def _lock_exists(self, lock_key: str) -> Optional[bool]:
        try:
            return bool(self.client.exists(lock_key))
        except Exception as exc:  # noqa: BLE001
            self._error("lock", "exists", exc)
            return None

    # ── main entry point ─────────────────────────────────────────────────
    def get_or_compute(self, key: str, compute: Callable[[], Any], *, bypass: bool = False,
                       ttl: Optional[int] = None) -> Tuple[Any, Dict[str, Any]]:
        """Return (value, meta). meta["status"] is one of hit, miss, bypass,
        disabled or error; meta["compute_ms"] is the time this call spent
        computing (0 on a hit) and meta["original_compute_ms"] is what the
        stored result originally cost."""
        self._count("requests")
        if bypass:
            # A fresh computation was asked for: do not read, but store the new result.
            self._count("bypassed")
            value, ms = self._compute(compute)
            self.set(key, value, ms, ttl)
            return value, {"status": "bypass", "compute_ms": ms}
        if self.client is None:
            value, ms = self._compute(compute)
            return value, {"status": "disabled", "compute_ms": ms}

        status, env = self.get(key)
        if status == "hit":
            return self._hit(env)
        if status == "error":
            self._count("misses")
            value, ms = self._compute(compute)
            self.set(key, value, ms, ttl)  # best effort; a failing Redis is skipped quickly
            return value, {"status": "error", "compute_ms": ms}

        # Miss: single flight inside this worker, then across workers.
        ent = self._local_lock(key)
        try:
            with ent[0]:
                status, env = self.get(key)  # another thread may have filled it while we waited
                if status == "hit":
                    self._count("single_flight_hits")
                    return self._hit(env)
                self._count("misses")
                return self._compute_with_remote_lock(key, compute, ttl)
        finally:
            self._release_local(key, ent)

    def _hit(self, env: dict) -> Tuple[Any, Dict[str, Any]]:
        self._count("hits")
        orig = float(env.get("compute_ms") or 0.0)
        with self._stats_lock:
            self.saved_ms_total += orig
        return env["value"], {"status": "hit", "compute_ms": 0.0, "original_compute_ms": orig,
                              "computed_at": env.get("computed_at")}

    def _compute(self, compute) -> Tuple[Any, float]:
        t = time.perf_counter()
        value = compute()
        ms = (time.perf_counter() - t) * 1000
        with self._stats_lock:
            self.compute_ms_total += ms
        return value, ms

    def _compute_with_remote_lock(self, key: str, compute, ttl) -> Tuple[Any, Dict[str, Any]]:
        lock_key, token = key + ":lock", secrets.token_hex(16)
        deadline = time.monotonic() + self.lock_wait_s
        waited = False
        while True:
            got = self._acquire_remote(lock_key, token)
            if got is None:  # Redis failed: compute without coordination
                value, ms = self._compute(compute)
                return value, {"status": "error", "compute_ms": ms}
            if got:
                try:
                    status, env = self.get(key)  # filled between our miss and the lock?
                    if status == "hit":
                        self._count("single_flight_hits")
                        return self._hit(env)
                    value, ms = self._compute(compute)  # an exception propagates; finally releases
                    self.set(key, value, ms, ttl)
                    return value, {"status": "miss", "compute_ms": ms, "waited_for_lock": waited}
                finally:
                    self._release_remote(lock_key, token)
            # Another worker is computing the same result: wait for it.
            if not waited:
                waited = True
                self._count("single_flight_waits")
            while time.monotonic() < deadline:
                time.sleep(self.poll_s)
                status, env = self.get(key)
                if status == "hit":
                    self._count("single_flight_hits")
                    return self._hit(env)
                exists = self._lock_exists(lock_key)
                if not exists:
                    break  # owner finished without a result (failed) or Redis hiccup: try to take over
            else:
                # Waited long enough: compute ourselves rather than block indefinitely.
                value, ms = self._compute(compute)
                self.set(key, value, ms, ttl)
                return value, {"status": "miss", "compute_ms": ms, "waited_for_lock": True,
                               "lock_wait_timeout": True}

    # ── observability ────────────────────────────────────────────────────
    def stats(self) -> Dict[str, Any]:
        with self._stats_lock:
            c, e = dict(self.counts), dict(self.errors)
            lat = sorted(self._latency)
            compute_total, saved_total = self.compute_ms_total, self.saved_ms_total
        lookups = c["hits"] + c["misses"]
        p = (lambda q: round(lat[min(len(lat) - 1, int(math.ceil(q * len(lat))) - 1)], 3)) if lat else (lambda q: None)
        return {
            "enabled": self.enabled, "key_schema": f"{self.prefix}:{SCHEMA}:<kind>:...",
            "ttl_seconds": self.ttl, "lock_ttl_seconds": self.lock_ttl_ms / 1000, "lock_wait_seconds": self.lock_wait_s,
            **c, "hit_ratio": round(c["hits"] / lookups, 4) if lookups else None,
            "errors": e, "redis_latency_ms": {"samples": len(lat), "p50": p(0.5), "p95": p(0.95),
                                              "max": round(lat[-1], 3) if lat else None},
            "compute_ms_total": round(compute_total, 1),
            "compute_ms_saved_by_hits": round(saved_total, 1),
        }
