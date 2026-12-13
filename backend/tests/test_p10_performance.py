"""
Phase 10 — the performance changes keep results identical.

  * LiveEdgeWorlds.reach_counts (frontier gather) == the original
    sparse-matrix level-synchronous BFS, world by world.
  * CoverageState.gain_given with the cached Reach(u) == a fresh computation,
    including after seeds are added (cache invalidation).
  * The metrics cache: a loaded store equals a computed one; the key changes
    with every input it depends on; one process computes while others wait;
    corrupt or mismatched files are recomputed.
"""
import json
import os
import random
import threading

import numpy as np
import pytest
import scipy.sparse as sp

from graphiq_analytics.metrics_cache import MetricsCache, cache_key
from graphiq_engine import SpreadEngine


def old_reach_counts(worlds, seed_idx):
    """The pre-Phase-10 implementation, verbatim in substance."""
    n, R = worlds.cg.n, worlds.R
    B = sp.csr_matrix((np.ones(worlds.live_edges, dtype=np.uint8), (worlds.block_dst, worlds.block_src)),
                      shape=(R * n, R * n))
    active = np.zeros(R * n, dtype=bool)
    active[(np.arange(R)[:, None] * n + np.asarray(seed_idx)[None, :]).ravel()] = True
    frontier = active.copy()
    while frontier.any():
        reached = (B @ frontier.astype(np.uint8)) > 0
        frontier = reached & ~active
        active |= frontier
    return active.reshape(R, n).sum(axis=1)


def fresh_gain_given(state, v, u):
    n, cov, total = state.n, state.covered, 0
    for w in range(state.R):
        if cov[w * n + v]:
            continue
        extra = set() if cov[w * n + u] else state._bfs(w, u)
        if v in extra:
            continue
        total += len(state._bfs(w, v, extra))
    return total / state.R


@pytest.fixture(scope="module")
def engine(full_bundle):
    return SpreadEngine(full_bundle.graph, dataset_hash=full_bundle.fingerprint)


def test_frontier_reach_counts_equal_original(engine):
    rng = random.Random(4)
    for sims, seed in ((50, 1), (300, 7)):
        w = engine.worlds(sims, seed)
        for k in (1, 3, 40, 200, 1000):
            S = rng.sample(range(engine.cg.n), k)
            assert np.array_equal(w.reach_counts(S), old_reach_counts(w, S)), (sims, k)
    assert np.array_equal(engine.worlds(10, 1).reach_counts([]), np.zeros(10))


def test_cached_gain_given_equals_fresh_computation(engine):
    rng = random.Random(8)
    st = engine.coverage(100, 3)
    nodes = list(range(engine.cg.n))
    for step in range(4):
        u = rng.choice(nodes)
        for v in rng.sample(nodes, 25):
            assert st.gain_given(v, u) == pytest.approx(fresh_gain_given(st, v, u), abs=0)
        st.add(rng.choice(nodes))           # invalidates the cache: covered set changed


def test_metrics_cache_round_trip_equals_computed(tmp_path, backend_dir):
    from conftest import make_settings
    from services.bootstrap import build_state, shutdown_state
    s = make_settings(tmp_path, data_dir=backend_dir, metrics_cache_dir=str(tmp_path / "cache"))
    a = build_state(s)
    b = build_state(s)
    try:
        assert (a.metrics_source, b.metrics_source) == ("computed", "cache")
        assert a.state_digest == b.state_digest
        for v in list(a.analytics.nodes)[::97]:
            assert a.analytics.raw[v] == b.analytics.raw[v]
            assert a.analytics.default_scores[v]["score"] == b.analytics.default_scores[v]["score"]
        assert a.analytics.partition == b.analytics.partition and a.analytics.modularity == b.analytics.modularity
        assert a.analytics.community_info == b.analytics.community_info
    finally:
        shutdown_state(a)
        shutdown_state(b)


def test_cache_key_changes_with_every_input():
    base = ("fp", "cfg", "ic-1", "model", 200, 101)
    k = cache_key(*base)
    for i, alt in enumerate(("fp2", "cfg2", "ic-2", "model2", 300, 102)):
        args = list(base)
        args[i] = alt
        assert cache_key(*args) != k, i
    assert cache_key(*base) == k


def test_one_process_computes_while_others_wait(tmp_path):
    calls = []
    lock = threading.Lock()

    def compute():
        with lock:
            calls.append(1)
        threading.Event().wait(0.5)
        return {"metrics": {"pagerank": {"a": 0.5, "b": 0.5}}, "singleton_spread": {"a": 1.0, "b": 1.0}}
    results = []
    threads = [threading.Thread(target=lambda: results.append(
        MetricsCache(str(tmp_path)).get_or_compute("k1", ["a", "b"], compute)[1])) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(calls) == 1
    assert sorted(results) == ["cache", "cache", "cache", "computed"]


def test_corrupt_or_mismatched_cache_is_recomputed(tmp_path):
    mc = MetricsCache(str(tmp_path))
    payload = {"metrics": {"pagerank": {"a": 1.0}}, "singleton_spread": {"a": 1.0}}
    mc.store("k", payload)
    assert mc.load("k", ["a"]) == payload
    assert mc.load("k", ["a", "b"]) is None                    # different graph
    assert mc.load("other", ["a"]) is None
    with open(os.path.join(str(tmp_path), "metrics-k.json"), "w") as f:
        f.write("{not json")
    assert mc.load("k", ["a"]) is None
    out, src = mc.get_or_compute("k", ["a"], lambda: payload)
    assert src == "computed" and mc.load("k", ["a"]) == payload


def test_stale_lock_from_a_crashed_worker_is_taken_over(tmp_path):
    mc = MetricsCache(str(tmp_path))
    lock = os.path.join(str(tmp_path), "metrics-k.json.lock")
    open(lock, "w").close()
    os.utime(lock, (0, 0))                                      # ancient lock: its owner is gone
    out, src = mc.get_or_compute("k", ["a"], lambda: {"metrics": {"pagerank": {"a": 1.0}}}, wait_s=2)
    assert src == "computed" and not os.path.exists(lock)


def test_old_cache_files_are_pruned(tmp_path):
    mc = MetricsCache(str(tmp_path))
    for i in range(6):
        mc.store(f"k{i}", {"metrics": {"pagerank": {}}})
        os.utime(os.path.join(str(tmp_path), f"metrics-k{i}.json"), (i, i))
    mc._prune()
    assert len([f for f in os.listdir(str(tmp_path)) if f.endswith(".json")]) == 3
