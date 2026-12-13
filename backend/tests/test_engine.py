"""
Unified Independent Cascade engine.

Exact checks use closed-form values or full enumeration of live-edge
outcomes (exact_expected_spread). Monte Carlo estimates are checked against
those exact values with a tolerance derived from their own standard error.
"""
import itertools
import math
import random

import networkx as nx
import pytest

from graphiq_engine import (
    MissingEdgeProbability,
    ProbabilityModel,
    SpreadCache,
    SpreadEngine,
    UnknownSeedError,
    p_eff,
)

P = "influence_probability"


def graph(edges, nodes=()):
    G = nx.DiGraph()
    G.add_nodes_from(nodes)
    for u, v, p in edges:
        G.add_edge(u, v, **{P: p, "audience_overlap": 0.5})
    return G


def engine(G, **kw):
    return SpreadEngine(G, dataset_hash="test", **kw)


def mc_close(E, seeds, exact, sims=20000, seed=1):
    r = E.expected_spread(seeds, sims, seed, use_cache=False)
    tol = 4 * r.standard_error + 1e-9
    assert abs(r.expected_spread - exact) <= tol, (r.expected_spread, exact, tol)
    return r


# ── closed-form graphs ─────────────────────────────────────────────────────
def test_chain_exact_and_monte_carlo():
    p = 0.5
    E = engine(graph([("a", "b", p), ("b", "c", p), ("c", "d", p)]))
    exact = 1 + p + p**2 + p**3
    assert E.exact_expected_spread(["a"]) == pytest.approx(exact)
    mc_close(E, ["a"], exact)
    # direction is respected: nothing flows back up the chain
    assert E.exact_expected_spread(["d"]) == pytest.approx(1.0)


def test_star_exact():
    p, k = 0.3, 6
    E = engine(graph([("hub", f"l{i}", p) for i in range(k)]))
    assert E.exact_expected_spread(["hub"]) == pytest.approx(1 + k * p)
    assert E.exact_expected_spread(["l0"]) == pytest.approx(1.0)
    mc_close(E, ["hub"], 1 + k * p)


def test_reciprocal_pair_counts_each_node_once():
    E = engine(graph([("a", "b", 0.7), ("b", "a", 0.7)]))
    assert E.exact_expected_spread(["a"]) == pytest.approx(1.7)
    assert E.exact_expected_spread(["a", "b"]) == pytest.approx(2.0)


def test_disconnected_components_add():
    E = engine(graph([("a", "b", 0.5), ("x", "y", 0.4)], nodes=["iso"]))
    assert E.exact_expected_spread(["a", "x"]) == pytest.approx(1.5 + 1.4)
    assert E.exact_expected_spread(["iso"]) == pytest.approx(1.0)
    r = E.expected_spread(["iso"], 200, 3, use_cache=False)
    assert r.expected_spread == 1.0 and r.standard_deviation == 0.0


def test_zero_probability_edges_never_fire():
    E = engine(graph([("a", "b", 0.0), ("b", "c", 1.0)]))
    r = E.expected_spread(["a"], 500, 1, use_cache=False)
    assert r.expected_spread == 1.0 and r.max_spread == 1


def test_certain_edges_always_fire():
    E = engine(graph([("a", "b", 1.0), ("b", "c", 1.0), ("c", "a", 1.0), ("c", "d", 1.0)]))
    r = E.expected_spread(["a"], 300, 1, use_cache=False)
    assert r.expected_spread == 4.0 and r.min_spread == 4 and r.standard_deviation == 0.0


def test_cycles_terminate_and_match_exact():
    edges = [("a", "b", 0.6), ("b", "c", 0.6), ("c", "a", 0.6), ("c", "d", 0.5), ("d", "b", 0.5)]
    E = engine(graph(edges))
    exact = E.exact_expected_spread(["a"])
    assert 1.0 <= exact <= 4.0
    mc_close(E, ["a"], exact)
    rng = random.Random(0)
    for _ in range(200):  # the literal frontier algorithm also terminates
        assert {"a"} <= E.reference_simulate(["a"], rng) <= {"a", "b", "c", "d"}


def test_overlapping_paths_counted_once():
    # a and b both point at c; c is counted once however it is reached
    p = 0.5
    E = engine(graph([("a", "c", p), ("b", "c", p)]))
    exact = 2 + (1 - (1 - p) ** 2)
    assert E.exact_expected_spread(["a", "b"]) == pytest.approx(exact)
    assert E.exact_expected_spread(["a", "b"]) < E.exact_expected_spread(["a"]) + E.exact_expected_spread(["b"])
    mc_close(E, ["a", "b"], exact)


def test_multiple_seeds_and_seed_already_reachable():
    E = engine(graph([("a", "b", 1.0)]))
    assert E.exact_expected_spread(["a", "b"]) == 2.0  # b is not counted twice
    r = E.expected_spread(["a", "b", "a"], 100, 1, use_cache=False)
    assert r.seed_ids == ["a", "b"] and r.expected_spread == 2.0


# ── invariants ─────────────────────────────────────────────────────────────
def test_reference_simulation_invariants(full_bundle):
    E = engine(full_bundle.graph)
    rng = random.Random(5)
    nodes = list(full_bundle.graph.nodes())
    for _ in range(50):
        seeds = rng.sample(nodes, rng.randint(1, 20))
        act = E.reference_simulate(seeds, rng)
        assert set(seeds) <= act
        assert len(act) <= E.eligible_node_count


def test_vectorised_matches_reference_on_real_graph(full_bundle):
    E = engine(full_bundle.graph)
    hubs = sorted(full_bundle.graph, key=full_bundle.graph.out_degree, reverse=True)[:10]
    fast = E.expected_spread(hubs, 3000, 11, use_cache=False)
    ref = E.reference_estimate(hubs, 3000, 12)
    tol = 4 * math.hypot(fast.standard_error, ref.standard_error)
    assert abs(fast.expected_spread - ref.expected_spread) <= tol


def test_reproducible_and_seed_sensitive(full_bundle):
    E = engine(full_bundle.graph)
    S = sorted(full_bundle.graph, key=full_bundle.graph.out_degree, reverse=True)[:5]
    a = E.expected_spread(S, 500, 99, use_cache=False)
    b = engine(full_bundle.graph).expected_spread(S, 500, 99, use_cache=False)
    assert a.to_dict() == b.to_dict()
    c = E.expected_spread(S, 500, 100, use_cache=False)
    assert c.cascade_distribution != a.cascade_distribution


def test_output_fields(full_bundle):
    E = engine(full_bundle.graph)
    S = list(full_bundle.graph)[:3]
    d = E.expected_spread(S, 200, 1, use_cache=False).to_dict()
    for k in ("seed_ids", "activated_node_count", "expected_spread", "spread_percentage",
              "standard_deviation", "confidence_interval", "simulation_count", "random_seed",
              "dataset_hash", "probability_model"):
        assert k in d
    assert "spread_multiplier" not in d
    assert d["spread_percentage"] == pytest.approx(100 * d["expected_spread"] / 4500, abs=1e-3)
    lo, hi = d["confidence_interval"]
    assert len(S) <= lo <= d["expected_spread"] <= hi <= 4500


def test_unknown_seed_rejected():
    E = engine(graph([("a", "b", 0.5)]))
    with pytest.raises(UnknownSeedError):
        E.expected_spread(["a", "zzz"], 10, 1)


# ── monotonicity and submodularity ─────────────────────────────────────────
SMALL = [("a", "b", 0.4), ("a", "c", 0.3), ("b", "d", 0.5), ("c", "d", 0.6),
         ("d", "e", 0.7), ("e", "b", 0.2), ("b", "a", 0.3), ("f", "e", 0.5), ("c", "f", 0.4)]


def test_exact_monotone_and_submodular_small_graph():
    """Checked on every pair A subset-of B and every v outside B (exact values)."""
    E = engine(graph(SMALL))
    nodes = list(E.cg.ids)
    sigma = {}
    for r in range(len(nodes) + 1):
        for S in itertools.combinations(nodes, r):
            sigma[frozenset(S)] = E.exact_expected_spread(list(S)) if S else 0.0
    for A, sA in sigma.items():
        for B, sB in sigma.items():
            if A <= B:
                assert sA <= sB + 1e-12  # monotone
                for v in nodes:
                    if v not in B:
                        gain_A = sigma[A | {v}] - sA
                        gain_B = sigma[B | {v}] - sB
                        assert gain_A >= gain_B - 1e-12  # diminishing returns
                        assert gain_B >= -1e-12


def test_monte_carlo_estimator_is_monotone_and_submodular_on_common_worlds(full_bundle):
    """With common random numbers, sigma_hat is a coverage function: these hold exactly."""
    E = engine(full_bundle.graph)
    rng = random.Random(3)
    nodes = sorted(full_bundle.graph, key=full_bundle.graph.out_degree, reverse=True)[:300]
    for _ in range(20):
        B = rng.sample(nodes, 12)
        A = B[:5]
        v = rng.choice([x for x in nodes if x not in B])
        sA = E.expected_spread(A, 300, 8, use_cache=False).expected_spread
        sB = E.expected_spread(B, 300, 8, use_cache=False).expected_spread
        sAv = E.expected_spread(A + [v], 300, 8, use_cache=False).expected_spread
        sBv = E.expected_spread(B + [v], 300, 8, use_cache=False).expected_spread
        assert sA <= sB
        assert (sAv - sA) >= (sBv - sB) - 1e-9
        assert sBv - sB >= 0


def test_marginal_gain_matches_difference_and_is_nonnegative(full_bundle):
    E = engine(full_bundle.graph)
    nodes = sorted(full_bundle.graph, key=full_bundle.graph.out_degree, reverse=True)[:50]
    S = nodes[:8]
    for v in nodes[8:20]:
        g = E.marginal_gain(v, S, 400, 4)
        diff = (E.expected_spread(S + [v], 400, 4, use_cache=False).expected_spread
                - E.expected_spread(S, 400, 4, use_cache=False).expected_spread)
        assert g >= 0
        assert g == pytest.approx(diff, abs=1e-9)
    assert E.marginal_gain(S[0], S, 400, 4) == 0.0  # already a seed


def test_coverage_state_equals_full_evaluation(full_bundle):
    E = engine(full_bundle.graph)
    S = sorted(full_bundle.graph, key=full_bundle.graph.out_degree, reverse=True)[:15]
    st = E.coverage(250, 6)
    for s in S:
        st.add(E.cg.index[s])
    assert st.spread == pytest.approx(E.expected_spread(S, 250, 6, use_cache=False).expected_spread)


# ── p_eff ──────────────────────────────────────────────────────────────────
def test_p_eff_default_is_edge_probability_without_double_discount():
    m = ProbabilityModel()
    assert p_eff({P: 0.08, "audience_overlap": 0.9}, m) == 0.08


def test_p_eff_linear_overlap_is_explicit_and_bounded():
    m = ProbabilityModel(overlap_adjustment="linear", overlap_strength=0.5)
    assert p_eff({P: 0.08, "audience_overlap": 0.5}, m) == pytest.approx(0.06)
    assert m.model_hash != ProbabilityModel().model_hash
    with pytest.raises(ValueError):
        ProbabilityModel(overlap_strength=1.5)


def test_p_eff_missing_and_invalid():
    with pytest.raises(MissingEdgeProbability):
        p_eff({}, ProbabilityModel())
    assert p_eff({}, ProbabilityModel(missing_policy="zero")) == 0.0
    with pytest.raises(ValueError):
        p_eff({P: 1.2}, ProbabilityModel())


def test_compiled_probabilities_valid_on_real_graph(full_bundle):
    E = engine(full_bundle.graph)
    assert ((E.cg.prob >= 0) & (E.cg.prob <= 1)).all()
    u, v, d = next(iter(full_bundle.graph.edges(data=True)))
    assert E.p_eff(u, v) == d[P]


# ── cache ──────────────────────────────────────────────────────────────────
class FakeRedis:
    def __init__(self, fail=False):
        self.store, self.fail, self.ttls = {}, fail, {}

    def get(self, k):
        if self.fail:
            raise ConnectionError("down")
        return self.store.get(k)

    def setex(self, k, ttl, v):
        if self.fail:
            raise ConnectionError("down")
        self.store[k], self.ttls[k] = v, ttl


def test_cache_hit_and_key_contents():
    G = graph([("a", "b", 0.5), ("b", "c", 0.5)])
    r = FakeRedis()
    E = engine(G, cache=SpreadCache(r, ttl_seconds=60))
    first = E.expected_spread(["b", "a"], 100, 1)
    second = E.expected_spread(["a", "b"], 100, 1)
    assert not first.cached and second.cached
    assert second.expected_spread == first.expected_spread
    (key,) = r.store
    assert ":test:" in key and E.model.model_hash in key and ":100:1:" in key and "ic-engine" in key
    assert r.ttls[key] == 60


def test_cache_never_reused_across_dataset_or_model():
    G = graph([("a", "b", 0.5)])
    r = FakeRedis()
    E1 = SpreadEngine(G, dataset_hash="v1", cache=SpreadCache(r))
    E2 = SpreadEngine(G, dataset_hash="v2", cache=SpreadCache(r))
    E3 = SpreadEngine(G, ProbabilityModel(overlap_adjustment="linear", overlap_strength=1.0),
                      dataset_hash="v1", cache=SpreadCache(r))
    E1.expected_spread(["a"], 50, 1)
    assert not E2.expected_spread(["a"], 50, 1).cached
    res3 = E3.expected_spread(["a"], 50, 1)
    assert not res3.cached and 1.0 <= res3.expected_spread <= 2.0  # p_eff = 0.5 * (1 - 0.5) = 0.25
    assert E3.p_eff("a", "b") == pytest.approx(0.25)
    assert len(r.store) == 3


def test_cache_failure_is_graceful():
    E = engine(graph([("a", "b", 1.0)]), cache=SpreadCache(FakeRedis(fail=True)))
    assert E.expected_spread(["a"], 20, 1).expected_spread == 2.0
    assert E.cache.errors >= 1
