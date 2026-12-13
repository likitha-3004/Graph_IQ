"""
Phase 9 — Independent Cascade validation against independent references.

Expected values are closed forms worked out by hand, or reference_ic.exact_spread
(live-edge enumeration on NetworkX, no engine code). Monte Carlo estimates are
accepted when they lie within 4 standard errors of the exact value: for a
correct estimator that fails about once in 16,000 runs, and each check uses a
fixed seed, so a pass is reproducible.
"""
import itertools
import math
import random

import networkx as nx
import numpy as np
import pytest

from graphiq_engine import SpreadEngine, UnknownSeedError
from reference_ic import P, estimate_spread, exact_spread, random_instance, simulate_ic

SIMS = 20_000


def G_of(edges, nodes=()):
    G = nx.DiGraph()
    G.add_nodes_from(nodes)
    for u, v, p in edges:
        G.add_edge(u, v, **{P: p})
    return G


def E_of(G):
    return SpreadEngine(G, dataset_hash="p9")


def assert_mc(E, seeds, exact, sims=SIMS, seed=11):
    r = E.expected_spread(seeds, sims, seed, use_cache=False)
    tol = 4 * r.standard_error + 1e-12
    assert abs(r.expected_spread - exact) <= tol, f"MC {r.expected_spread} vs exact {exact} (tol {tol})"
    return r


# ── mandatory topologies ───────────────────────────────────────────────────
@pytest.mark.parametrize("p", [0.3, 0.5, 0.9])
def test_chain_a_b_c(p):
    G = G_of([("A", "B", p), ("B", "C", p)])
    E = E_of(G)
    hand = 1 + p + p * p                      # A always; B w.p. p; C needs both edges
    assert exact_spread(G, ["A"]) == pytest.approx(hand)
    assert E.exact_expected_spread(["A"]) == pytest.approx(hand)
    assert_mc(E, ["A"], hand)
    # propagation really travels the chain: C is activated in some trials from seed A
    rng = random.Random(3)
    assert any("C" in E.reference_simulate(["A"], rng) for _ in range(500))
    # and never backwards
    assert E.exact_expected_spread(["C"]) == pytest.approx(1.0)


def test_chain_with_certain_edges_reaches_the_end_every_time():
    E = E_of(G_of([("A", "B", 1.0), ("B", "C", 1.0)]))
    r = E.expected_spread(["A"], 500, 1, use_cache=False)
    assert r.expected_spread == 3.0 and r.min_spread == 3 and r.max_spread == 3


@pytest.mark.parametrize("p", [0.2, 0.6])
def test_star_hub_propagation(p):
    G = G_of([("A", "B", p), ("A", "C", p), ("A", "D", p)])
    E = E_of(G)
    hand = 1 + 3 * p
    assert exact_spread(G, ["A"]) == pytest.approx(hand)
    assert E.exact_expected_spread(["A"]) == pytest.approx(hand)
    assert_mc(E, ["A"], hand)
    for leaf in "BCD":                         # leaves cannot reach the hub
        assert E.exact_expected_spread([leaf]) == pytest.approx(1.0)


@pytest.mark.parametrize("p", [0.4, 1.0])
def test_reciprocal_pair_no_repeated_activation(p):
    G = G_of([("A", "B", p), ("B", "A", p)])
    E = E_of(G)
    assert E.exact_expected_spread(["A"]) == pytest.approx(1 + p)
    r = E.expected_spread(["A"], 2000, 5, use_cache=False)
    assert r.max_spread <= 2                    # a cycle never counts a node twice
    rng = random.Random(9)
    for _ in range(2000):
        active, acts, _ = simulate_ic(G, ["A"], rng)
        assert all(c == 1 for c in acts.values())
        assert len(active) <= 2
        eng = E.reference_simulate(["A"], rng)
        assert eng <= {"A", "B"} and "A" in eng


def test_disconnected_seed_does_not_reach_other_component():
    G = G_of([("A", "B", 1.0), ("C", "D", 1.0)])
    E = E_of(G)
    r = E.expected_spread(["A"], 1000, 2, use_cache=False)
    assert r.expected_spread == 2.0 and r.max_spread == 2      # A, B only — never C or D
    rng = random.Random(4)
    for _ in range(300):
        assert E.reference_simulate(["A"], rng) == {"A", "B"}
    assert E.expected_spread(["A", "C"], 500, 2, use_cache=False).expected_spread == 4.0


# ── probability edge cases ─────────────────────────────────────────────────
def test_probability_zero_never_fires():
    E = E_of(G_of([("A", "B", 0.0), ("B", "C", 1.0)]))
    r = E.expected_spread(["A"], 2000, 1, use_cache=False)
    assert r.expected_spread == 1.0 and r.max_spread == 1


def test_probability_one_always_fires():
    E = E_of(G_of([("A", "B", 1.0), ("A", "C", 1.0), ("C", "D", 1.0)]))
    r = E.expected_spread(["A"], 2000, 1, use_cache=False)
    assert r.expected_spread == 4.0 and r.standard_deviation == 0.0


def test_very_small_probability():
    p = 1e-6
    G = G_of([("A", "B", p)])
    E = E_of(G)
    assert E.exact_expected_spread(["A"]) == pytest.approx(1 + p, rel=0, abs=1e-15)
    r = E.expected_spread(["A"], 5000, 7, use_cache=False)
    assert 1.0 <= r.expected_spread <= 1.0 + 4 / 5000   # at most a handful of hits, never below 1
    assert E.p_eff("A", "B") == pytest.approx(p)


@pytest.mark.parametrize("p", [0.3, 0.7])
def test_overlapping_paths_counted_once(p):
    # A -> B -> D and A -> C -> D: D is reached if either path is live
    G = G_of([("A", "B", p), ("A", "C", p), ("B", "D", p), ("C", "D", p)])
    E = E_of(G)
    hand = 1 + 2 * p + (1 - (1 - p * p) ** 2)
    assert exact_spread(G, ["A"]) == pytest.approx(hand)
    assert E.exact_expected_spread(["A"]) == pytest.approx(hand)
    assert_mc(E, ["A"], hand)


# ── engine vs independent reference on random graphs ───────────────────────
@pytest.mark.parametrize("inst", range(12))
def test_engine_exact_and_monte_carlo_match_independent_reference(inst):
    G = random_instance(1000 + inst, n=7, m=10)
    E = E_of(G)
    rng = random.Random(inst)
    nodes = sorted(G.nodes())
    for k in (1, 2, 3):
        S = rng.sample(nodes, k)
        ref = exact_spread(G, S)
        assert E.exact_expected_spread(S) == pytest.approx(ref, rel=1e-12)
        assert_mc(E, S, ref, sims=8000, seed=inst)
        mean, se = estimate_spread(G, S, 4000, seed=inst)
        assert abs(mean - ref) <= 4 * se + 1e-12


def test_full_graph_engine_matches_independent_simulator(full_bundle):
    """The vectorised live-edge estimator and a literal Python IC agree on the real graph."""
    G = full_bundle.graph
    E = SpreadEngine(G, dataset_hash=full_bundle.fingerprint)
    # the default probability model passes the stored probability through unchanged
    for u, v, d in list(G.edges(data=True))[:200]:
        assert E.p_eff(u, v) == pytest.approx(float(d[P]))
    top = sorted(G.nodes(), key=lambda v: -G.out_degree(v))
    for S in (top[:1], top[:5], top[100:110]):
        eng = E.expected_spread(S, 4000, 17, use_cache=False)
        mean, se = estimate_spread(G, S, 4000, seed=23)
        assert abs(eng.expected_spread - mean) <= 4 * math.hypot(eng.standard_error, se), (S, eng.expected_spread, mean)


# ── invariants ─────────────────────────────────────────────────────────────
def test_seeds_active_each_node_once_and_bounded(full_bundle):
    G = full_bundle.graph
    E = SpreadEngine(G, dataset_hash=full_bundle.fingerprint)
    n = G.number_of_nodes()
    rng = random.Random(1)
    nodes = sorted(G.nodes())
    for k in (1, 3, 25):
        S = rng.sample(nodes, k)
        r = E.expected_spread(S, 1000, 3, use_cache=False)
        assert r.min_spread >= k                     # every seed counts in every trial
        assert r.max_spread <= n
        assert r.eligible_node_count == n
        assert 0 <= r.spread_percentage <= 100
        for _ in range(50):
            active, acts, _ = simulate_ic(G, S, rng)
            assert set(S) <= active and max(acts.values()) == 1 and len(active) <= n
            eng = E.reference_simulate(S, rng)
            assert set(S) <= eng and len(eng) <= n


def test_fixed_seed_is_reproducible_and_seed_matters(full_bundle):
    G = full_bundle.graph
    S = sorted(G.nodes(), key=lambda v: -G.out_degree(v))[:5]
    a = SpreadEngine(G, dataset_hash="x").expected_spread(S, 2000, 42, use_cache=False)
    b = SpreadEngine(G, dataset_hash="x").expected_spread(S, 2000, 42, use_cache=False)   # fresh engine
    c = SpreadEngine(G, dataset_hash="x").expected_spread(S, 2000, 43, use_cache=False)
    assert a.to_dict() == b.to_dict()
    assert a.cascade_distribution != c.cascade_distribution


@pytest.mark.parametrize("inst", range(6))
def test_exact_spread_is_monotone_and_submodular(inst):
    G = random_instance(2000 + inst, n=6, m=9)
    nodes = sorted(G.nodes())
    val = {}
    for r in range(len(nodes) + 1):
        for S in itertools.combinations(nodes, r):
            val[S] = exact_spread(G, S)
    for S in val:
        for v in nodes:
            if v in S:
                continue
            Sv = tuple(sorted(S + (v,)))
            assert val[Sv] >= val[S] - 1e-12                              # monotone
            for w in nodes:                                               # submodular: gain shrinks as the set grows
                if w in S or w == v:
                    continue
                Sw = tuple(sorted(S + (w,)))
                Swv = tuple(sorted(S + (w, v)))
                assert val[Swv] - val[Sw] <= val[Sv] - val[S] + 1e-12


def test_monte_carlo_monotone_and_gains_nonnegative_on_common_worlds(full_bundle):
    G = full_bundle.graph
    E = SpreadEngine(G, dataset_hash=full_bundle.fingerprint)
    rng = random.Random(5)
    nodes = sorted(G.nodes())
    S = []
    prev = 0.0
    for _ in range(15):
        v = rng.choice(nodes)
        gain = E.marginal_gain(v, S, 500, 9)
        assert gain >= 0.0
        S.append(v)
        cur = E.expected_spread(S, 500, 9, use_cache=False).expected_spread
        assert cur >= prev - 1e-9                                         # adding seeds never lowers sigma_hat
        assert cur - prev == pytest.approx(gain, abs=1e-9) or v in S[:-1]
        prev = cur


def test_unknown_seed_is_rejected():
    E = E_of(G_of([("A", "B", 0.5)]))
    with pytest.raises(UnknownSeedError):
        E.expected_spread(["Z"], 100, 1)
