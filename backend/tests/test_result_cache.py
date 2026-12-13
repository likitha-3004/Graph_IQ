"""Redis result cache: keys, hits/misses, bypass, failure handling, single flight,
invalidation, and the optimizer/Monte Carlo/cache endpoints (in-memory fake Redis,
so the suite needs no Redis server)."""
from __future__ import annotations

import fnmatch
import json
import threading
import time

import numpy as np
import pytest

from services.result_cache import ResultCache, canonical_hash


class FakeRedis:
    """Thread-safe subset of redis-py used by the caches (string values, PX/EX expiry)."""

    def __init__(self):
        self.d, self.exp, self.lock, self.down = {}, {}, threading.Lock(), False

    def _alive(self, k):
        if self.down:
            raise ConnectionError("redis down")
        if k in self.exp and self.exp[k] <= time.monotonic():
            self.d.pop(k, None)
            self.exp.pop(k, None)

    def ping(self):
        if self.down:
            raise ConnectionError("redis down")
        return True

    def get(self, k):
        with self.lock:
            self._alive(k)
            return self.d.get(k)

    def setex(self, k, ttl, v):
        with self.lock:
            self._alive(k)
            self.d[k], self.exp[k] = v, time.monotonic() + ttl

    def set(self, k, v, nx=False, px=None):
        with self.lock:
            self._alive(k)
            if nx and k in self.d:
                return None
            self.d[k] = v
            if px:
                self.exp[k] = time.monotonic() + px / 1000
            return True

    def exists(self, k):
        with self.lock:
            self._alive(k)
            return int(k in self.d)

    def delete(self, *ks):
        with self.lock:
            n = 0
            for k in ks:
                self._alive(k)
                n += self.d.pop(k, None) is not None
                self.exp.pop(k, None)
            return n

    unlink = delete

    def eval(self, script, nkeys, key, token):  # compare-and-delete only
        with self.lock:
            self._alive(key)
            if self.d.get(key) == token:
                del self.d[key]
                self.exp.pop(key, None)
                return 1
            return 0

    def scan_iter(self, match="*", count=100):
        if self.down:
            raise ConnectionError("redis down")
        return [k for k in list(self.d) if fnmatch.fnmatch(k, match)]


def make(client=None, **kw):
    return ResultCache(FakeRedis() if client is None else client, **kw)


KEYARGS = dict(dataset="d1", model="m1", engine="e1", code="c1", label="celf")


# ── keys ──────────────────────────────────────────────────────────────────
def test_key_is_deterministic_and_order_independent():
    rc = make()
    a = rc.key("optimizer", inputs={"budget": 1.0, "filters": {"a": 1, "b": 2}}, **KEYARGS)
    b = rc.key("optimizer", inputs={"filters": {"b": 2, "a": 1}, "budget": 1.0}, **KEYARGS)
    assert a == b and len(a) < 200 and a.startswith("graphiq:v1:optimizer:d1:m1:e1:c1:celf:")


@pytest.mark.parametrize("change", [{"dataset": "d2"}, {"model": "m2"}, {"engine": "e2"}, {"code": "c2"},
                                    {"label": "greedy"}])
def test_every_namespace_component_changes_the_key(change):
    rc = make()
    base = rc.key("optimizer", inputs={"budget": 1.0}, **KEYARGS)
    assert rc.key("optimizer", inputs={"budget": 1.0}, **{**KEYARGS, **change}) != base


def test_every_input_changes_the_key():
    base = {"budget": 50000.0, "niche": None, "locked": [], "worlds": [200, 101]}
    h = canonical_hash(base)
    for k, v in {"budget": 50001.0, "niche": "Payments", "locked": ["user_1"], "worlds": [200, 102]}.items():
        assert canonical_hash({**base, k: v}) != h


# ── hits, misses, bypass ─────────────────────────────────────────────────
def test_miss_then_hit_returns_identical_value_and_types():
    rc = make()
    calls = []
    value = {"i": np.int64(3), "f": np.float64(0.1), "arr": np.arange(3), "nested": {"x": [1.5, 2]}}

    def compute():
        calls.append(1)
        return value

    v1, m1 = rc.get_or_compute("graphiq:v1:t:k", compute)
    v2, m2 = rc.get_or_compute("graphiq:v1:t:k", compute)
    assert m1["status"] == "miss" and m2["status"] == "hit" and len(calls) == 1
    assert v2 == {"i": 3, "f": 0.1, "arr": [0, 1, 2], "nested": {"x": [1.5, 2]}}
    assert type(v2["i"]) is int and type(v2["f"]) is float
    s = rc.stats()
    assert s["hits"] == 1 and s["misses"] == 1 and s["hit_ratio"] == 0.5 and s["compute_ms_saved_by_hits"] >= 0


def test_bypass_recomputes_and_refreshes_the_entry():
    rc = make()
    n = iter(range(10))
    rc.get_or_compute("graphiq:v1:t:k", lambda: {"n": next(n)})
    v, m = rc.get_or_compute("graphiq:v1:t:k", lambda: {"n": next(n)}, bypass=True)
    assert m["status"] == "bypass" and v == {"n": 1}
    assert rc.get_or_compute("graphiq:v1:t:k", lambda: {"n": next(n)})[0] == {"n": 1}
    assert rc.stats()["bypassed"] == 1


def test_disabled_cache_is_a_pass_through():
    rc = ResultCache(None)
    v, m = rc.get_or_compute("k", lambda: {"x": 1})
    assert v == {"x": 1} and m["status"] == "disabled" and rc.stats()["enabled"] is False


def test_entries_expire():
    r = FakeRedis()
    rc = make(r, ttl_seconds=60)
    rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 1})
    r.exp["graphiq:v1:t:k"] = time.monotonic() - 1  # simulate the TTL running out
    assert rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 2})[1]["status"] == "miss"


# ── failures are never hits ──────────────────────────────────────────────
def test_redis_down_computes_and_counts_a_connection_error():
    r = FakeRedis()
    rc = make(r)
    r.down = True
    v, m = rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 1})
    assert v == {"x": 1} and m["status"] == "error"
    s = rc.stats()
    assert s["hits"] == 0 and s["errors"]["connection"] >= 1


def test_corrupt_entry_is_a_serialization_error_not_a_hit():
    r = FakeRedis()
    rc = make(r)
    r.setex("graphiq:v1:t:k", 60, "{not json")
    v, m = rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 1})
    assert v == {"x": 1} and m["status"] == "error" and rc.stats()["errors"]["serialization"] == 1
    assert rc.stats()["hits"] == 0
    assert rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 9})[0] == {"x": 1}  # overwritten by the fresh value


def test_unserializable_value_is_returned_but_not_stored():
    rc = make()
    v, _ = rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": float("nan")})
    assert np.isnan(v["x"]) and rc.stats()["errors"]["serialization"] == 1
    assert rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 1.0})[1]["status"] == "miss"


# ── single flight and locks ──────────────────────────────────────────────
def test_concurrent_identical_requests_compute_once():
    rc = make()
    calls, barrier = [], threading.Barrier(8)

    def compute():
        calls.append(1)
        time.sleep(0.2)
        return {"x": 42}

    out = []

    def worker():
        barrier.wait()
        out.append(rc.get_or_compute("graphiq:v1:t:k", compute))

    ts = [threading.Thread(target=worker) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(calls) == 1 and all(v == {"x": 42} for v, _ in out)
    assert sum(1 for _, m in out if m["status"] == "hit") == 7


def test_failed_computation_releases_the_lock():
    r = FakeRedis()
    rc = make(r)

    def boom():
        raise RuntimeError("optimizer failed")

    with pytest.raises(RuntimeError):
        rc.get_or_compute("graphiq:v1:t:k", boom)
    assert r.get("graphiq:v1:t:k:lock") is None and r.get("graphiq:v1:t:k") is None
    assert rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 1})[0] == {"x": 1}


def test_waiter_takes_over_when_the_lock_owner_dies():
    r = FakeRedis()
    rc = make(r, lock_wait_s=10, poll_s=0.01)
    r.set("graphiq:v1:t:k:lock", "other-worker", nx=True, px=200)  # a crashed owner's lock
    t = time.perf_counter()
    v, m = rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 7})
    assert v == {"x": 7} and m["status"] == "miss" and m["waited_for_lock"] is True
    assert time.perf_counter() - t < 2  # took over once the lock expired, did not wait 10 s


def test_waiter_gives_up_after_lock_wait_and_computes():
    r = FakeRedis()
    rc = make(r, lock_wait_s=0.1, poll_s=0.01)
    r.set("graphiq:v1:t:k:lock", "slow-worker", nx=True, px=60_000)
    v, m = rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": 3})
    assert v == {"x": 3} and m.get("lock_wait_timeout") is True
    assert r.get("graphiq:v1:t:k:lock") == "slow-worker"  # never deletes a lock it does not own


def test_waiter_receives_the_owners_result():
    r = FakeRedis()
    rc = make(r, lock_wait_s=5, poll_s=0.01)
    r.set("graphiq:v1:t:k:lock", "owner", nx=True, px=5000)

    def owner_finishes():
        time.sleep(0.1)
        ResultCache(r).set("graphiq:v1:t:k", {"x": "from owner"}, 12.0)
        r.eval("", 1, "graphiq:v1:t:k:lock", "owner")

    threading.Thread(target=owner_finishes).start()
    v, m = rc.get_or_compute("graphiq:v1:t:k", lambda: {"x": "duplicate work"})
    assert v == {"x": "from owner"} and m["status"] == "hit"


# ── invalidation ─────────────────────────────────────────────────────────
def test_invalidation_deletes_only_graphiq_keys():
    r = FakeRedis()
    rc = make(r)
    for k in ("graphiq:v1:optimizer:a", "graphiq:v1:optimizer:b", "graphiq:v1:other:c", "app:session:1"):
        r.setex(k, 60, "{}")
    assert rc.invalidate("optimizer") == 2
    assert r.get("graphiq:v1:other:c") is not None and r.get("app:session:1") is not None
    assert rc.invalidate() == 1 and r.get("app:session:1") is not None
    with pytest.raises(ValueError):
        rc.invalidate_pattern("*")


def test_spread_cache_corrupt_entry_is_not_a_hit():
    from graphiq_engine import SpreadCache

    r = FakeRedis()
    sc = SpreadCache(r)
    r.setex("k", 60, "{bad")
    assert sc.get("k") is None and sc.hits == 0 and sc.serialization_errors == 1 and sc.misses == 1


# ── API integration (fake Redis injected into the running app) ──────────
@pytest.fixture()
def cached_app(client, app_state):
    old = app_state.result_cache, app_state.engine.cache.client
    fake = FakeRedis()
    app_state.result_cache = ResultCache(fake, ttl_seconds=900)
    app_state.engine.cache.client = fake
    try:
        yield fake
    finally:
        app_state.result_cache, app_state.engine.cache.client = old


def _strip(b):
    b = json.loads(json.dumps(b))
    b.pop("execution_time_ms"), b.pop("cached")
    b["evaluation"].pop("evaluation_time_ms")
    return b


def test_api_optimizer_cached_equals_fresh(client, cached_app):
    body = {"budget": 15000}
    a = client.post("/api/v1/optimize/celf", json=body).json()
    b = client.post("/api/v1/optimize/celf", json=body).json()
    f = client.post("/api/v1/optimize/celf", json={**body, "use_cache": False}).json()
    assert (a["cached"], b["cached"], f["cached"]) == (False, True, False)
    assert _strip(a) == _strip(b) == _strip(f)
    other = client.post("/api/v1/optimize/celf", json={"budget": 15001}).json()
    assert other["cached"] is False


def test_api_deprecated_alias_shares_the_entry_but_keeps_its_own_path(client, cached_app):
    a = client.post("/api/v1/optimize/prefilter-celf", json={"budget": 12000}).json()
    b = client.post("/api/v1/optimize/graphsage-celf", json={"budget": 12000}).json()
    assert a["deprecated_path"] is None and b["deprecated_path"] == "/api/v1/optimize/prefilter-celf"
    assert b["cached"] is True and a["seed_ids"] == b["seed_ids"]


def test_api_validation_runs_before_the_cache(client, cached_app):
    r = client.post("/api/v1/optimize/celf", json={"budget": 15000, "locked_seed_ids": ["nobody"]})
    assert r.status_code == 422


def test_api_monte_carlo_use_cache(client, cached_app):
    body = {"seed_ids": ["user_3153", "user_618"], "num_simulations": 100, "random_seed": 5}
    a = client.post("/api/v1/evaluate/monte-carlo", json=body).json()
    b = client.post("/api/v1/evaluate/monte-carlo", json=body).json()
    f = client.post("/api/v1/evaluate/monte-carlo", json={**body, "use_cache": False}).json()
    assert (a["cached"], b["cached"], f["cached"]) == (False, True, False)
    assert a["expected_spread"] == b["expected_spread"] == f["expected_spread"]


def test_api_redis_failure_is_not_a_hit(client, cached_app):
    client.post("/api/v1/optimize/celf", json={"budget": 14000})
    cached_app.down = True
    r = client.post("/api/v1/optimize/celf", json={"budget": 14000})
    assert r.status_code == 200 and r.json()["cached"] is False
    h = client.get("/api/v1/cache/stats").json()
    assert h["optimizer_results"]["errors"]["connection"] >= 1


def test_api_cache_endpoints(client, cached_app):
    s = client.get("/api/v1/cache/stats")
    assert s.status_code == 200 and {"health", "optimizer_results", "spread_results", "configuration"} <= set(s.json())
    assert client.get("/api/v1/cache/health").status_code == 200
    client.post("/api/v1/optimize/celf", json={"budget": 13000})
    cached_app.set("unrelated", "keep")
    r = client.post("/api/admin/cache/invalidate", json={"scope": "optimizer"})
    assert r.status_code == 200 and r.json()["deleted"]["optimizer"] >= 1 and cached_app.get("unrelated") == "keep"
    assert client.post("/api/v1/optimize/celf", json={"budget": 13000}).json()["cached"] is False


def test_api_cache_endpoints_need_auth_and_admin(client):
    from fastapi.testclient import TestClient

    anon = TestClient(client.app)
    assert anon.get("/api/v1/cache/stats").status_code == 401
    anon.post("/api/auth/register", json={"username": "cacheuser1", "email": "c1@example.org",
                                          "password": "Cache-user-pass-1"})
    tok = anon.post("/api/auth/login", data={"username": "cacheuser1", "password": "Cache-user-pass-1"}).json()["access_token"]
    r = anon.post("/api/admin/cache/invalidate", json={"scope": "all"}, headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403
