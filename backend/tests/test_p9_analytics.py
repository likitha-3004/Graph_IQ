"""
Phase 9 — graph analytics against hand-calculated values and NetworkX.

Edge u -> v means influence flows u -> v. PageRank runs on the reversed graph
(endorsement direction), closeness is OUT-closeness with the Wasserman-Faust
correction, weighted path length is -ln p. Each expected value below is worked
out by hand in the comment beside it.
"""
import math

import networkx as nx
import numpy as np
import pytest

from graphiq_analytics.config import AnalyticsConfig
from graphiq_analytics.store import AnalyticsStore
from reference_ic import modularity, pagerank_power

EXACT = AnalyticsConfig(betweenness_k=None)


def store_of(edges, nodes=(), cfg=EXACT):
    G = nx.DiGraph()
    for v in nodes:
        G.add_node(v)
    for u, v, p in edges:
        G.add_edge(u, v, influence_probability=p)
    for v in G.nodes():
        G.nodes[v].update(niche="Generative AI", industry="Artificial Intelligence & Data", followers=100,
                          account_active=True, cost_quote=1000.0, platform="LinkedIn", influencer_name=v)
    return AnalyticsStore(G, {(u, v): p for u, v, p in edges}, config=cfg)


def raw(st, metric):
    return {v: st.raw[v][metric] for v in st.nodes}


# ── degree ─────────────────────────────────────────────────────────────────
def test_star_degree_and_closeness():
    st = store_of([("hub", "a", 0.5), ("hub", "b", 0.5), ("hub", "c", 0.5)])
    # n = 4, normaliser n-1 = 3. hub: out 3 -> 3/3 = 1; each leaf: in 1 -> 1/3
    assert st.raw["hub"]["degree_centrality"] == pytest.approx(1.0)
    for leaf in "abc":
        assert st.raw[leaf]["degree_centrality"] == pytest.approx(1 / 3)
        assert st.raw[leaf]["in_degree"] == 1 and st.raw[leaf]["out_degree"] == 0
    # out-closeness: hub reaches r=3 nodes at total distance 3 -> (3/3)*(3/3) = 1; leaves reach none -> 0
    assert st.raw["hub"]["closeness"] == pytest.approx(1.0)
    assert all(st.raw[leaf]["closeness"] == 0.0 for leaf in "abc")
    # no node lies between two others
    assert all(v == 0.0 for v in raw(st, "betweenness_unweighted").values())
    # strength = sum of p
    assert st.raw["hub"]["out_strength"] == pytest.approx(1.5)
    assert st.raw["a"]["in_strength"] == pytest.approx(0.5)


def test_path_betweenness_and_closeness_by_hand():
    p = math.exp(-1)  # distance -ln p = 1 per hop, so weighted == unweighted here
    st = store_of([("a", "b", p), ("b", "c", p), ("c", "d", p)])
    # betweenness, normaliser (n-1)(n-2) = 6. b lies on a->c, a->d: 2/6. c on a->d, b->d: 2/6.
    for m in ("betweenness", "betweenness_unweighted"):
        b = raw(st, m)
        assert b["b"] == pytest.approx(2 / 6) and b["c"] == pytest.approx(2 / 6)
        assert b["a"] == 0.0 and b["d"] == 0.0
    # out-closeness C = (r/s)*(r/(n-1)):
    #   a: r=3, s=1+2+3=6 -> 0.5 ; b: r=2, s=3 -> 4/9 ; c: r=1, s=1 -> 1/3 ; d: 0
    expect = {"a": 0.5, "b": 4 / 9, "c": 1 / 3, "d": 0.0}
    for m in ("closeness", "closeness_weighted"):
        got = raw(st, m)
        for v, e in expect.items():
            assert got[v] == pytest.approx(e, rel=1e-9)


def test_weighted_closeness_uses_negative_log_probability():
    st = store_of([("a", "b", math.exp(-2)), ("b", "c", math.exp(-1))])
    # weighted distances from a: to b = 2, to c = 3 -> r=2, s=5 -> (2/5)*(2/2) = 0.4
    assert st.raw["a"]["closeness_weighted"] == pytest.approx(0.4)
    # hop distances from a: 1 and 2 -> (2/3)*(2/2)
    assert st.raw["a"]["closeness"] == pytest.approx(2 / 3)


def test_weighted_betweenness_follows_most_probable_path():
    # two routes a -> d: via b (0.9 * 0.9 = 0.81) and via c (0.5 * 0.5 = 0.25)
    st = store_of([("a", "b", 0.9), ("b", "d", 0.9), ("a", "c", 0.5), ("c", "d", 0.5)])
    w, u = raw(st, "betweenness"), raw(st, "betweenness_unweighted")
    # weighted: only b carries the a->d pair -> 1/((n-1)(n-2)) = 1/6 ; c carries nothing
    assert w["b"] == pytest.approx(1 / 6) and w["c"] == 0.0
    # hop count: both routes have length 2, the pair is split -> 0.5/6 each
    assert u["b"] == pytest.approx(0.5 / 6) and u["c"] == pytest.approx(0.5 / 6)


# ── PageRank ───────────────────────────────────────────────────────────────
def test_pagerank_matches_independent_power_iteration():
    edges = [("a", "b", 0.9), ("a", "c", 0.3), ("b", "c", 0.5), ("c", "a", 0.2), ("d", "a", 0.7)]
    st = store_of(edges)
    # endorsement direction: v passes rank to u for every influence edge u -> v, weighted by p
    rev = {(v, u): p for u, v, p in edges}
    ref = pagerank_power(rev, st.nodes, alpha=0.85)
    got = raw(st, "pagerank")
    assert sum(got.values()) == pytest.approx(1.0)
    for v in st.nodes:
        assert got[v] == pytest.approx(ref[v], abs=1e-8)


def test_pagerank_two_node_closed_form():
    # one influence edge a -> b. Reversed: b -> a; b has out-weight, a is dangling.
    # x_a = (1-d)/2 + d*x_a/2 + d*x_b ; x_b = (1-d)/2 + d*x_a/2 ; x_a + x_b = 1
    d = 0.85
    st = store_of([("a", "b", 0.4)])
    got = raw(st, "pagerank")
    # solve the two equations exactly
    A = np.array([[1 - d / 2, -d], [-d / 2, 1.0]])
    rhs = np.array([(1 - d) / 2, (1 - d) / 2])
    xa, xb = np.linalg.solve(A, rhs)
    assert xa + xb == pytest.approx(1.0)
    assert got["a"] == pytest.approx(xa, abs=1e-9) and got["b"] == pytest.approx(xb, abs=1e-9)
    assert got["a"] > got["b"]  # the creator who is followed ranks higher


# ── communities ────────────────────────────────────────────────────────────
def test_louvain_finds_two_cliques_and_reports_true_modularity():
    edges = []
    for group in (["a1", "a2", "a3", "a4"], ["b1", "b2", "b3", "b4"]):
        for u in group:
            for v in group:
                if u != v:
                    edges.append((u, v, 0.8))
    edges.append(("a1", "b1", 0.05))  # one weak bridge
    st = store_of(edges)
    part = st.partition
    assert len({part[v] for v in part}) == 2
    assert len({part[v] for v in ("a1", "a2", "a3", "a4")}) == 1
    assert part["a1"] != part["b1"]
    # undirected weight = p(u,v) + p(v,u); each clique pair weighs 1.6, the bridge 0.05
    U = nx.Graph()
    for u, v, p in edges:
        if U.has_edge(u, v):
            U[u][v]["weight"] += p
        else:
            U.add_edge(u, v, weight=p)
    q_ref = modularity(U, part)
    assert st.modularity == pytest.approx(q_ref, abs=1e-12)
    assert st.modularity == pytest.approx(nx.community.modularity(
        U, [set(v for v in part if part[v] == c) for c in set(part.values())], weight="weight"), abs=1e-12)
    # by hand: m = 2*6*1.6 + 0.05 = 19.25; each community has L_c = 9.6 and d_c = 19.25
    m = 19.25
    assert st.modularity == pytest.approx(2 * (9.6 / m - (19.25 / (2 * m)) ** 2), abs=1e-12)


def test_louvain_is_deterministic():
    edges = [(f"n{i}", f"n{(i * 7 + 3) % 30}", 0.3 + (i % 5) / 10) for i in range(30)]
    a, b = store_of(edges), store_of(edges)
    assert a.partition == b.partition and a.modularity == b.modularity


# ── influence score normalisation ──────────────────────────────────────────
def test_influence_score_is_weighted_sum_of_minmax_metrics():
    edges = [("a", "b", 0.9), ("a", "c", 0.3), ("b", "c", 0.5), ("c", "d", 0.2), ("d", "e", 0.7), ("a", "e", 0.1)]
    st = store_of(edges)
    w = st.cfg.score_weights
    assert sum(w.values()) == pytest.approx(1.0)
    norm = {}
    for m in w:
        vals = raw(st, m)
        lo, hi = min(vals.values()), max(vals.values())
        norm[m] = {v: (vals[v] - lo) / (hi - lo) if hi > lo else 0.0 for v in vals}
        assert min(norm[m].values()) == 0.0 and (max(norm[m].values()) == 1.0 or hi == lo)
    scores = st.scores()
    for v in st.nodes:
        expect = sum(w[m] * norm[m][v] for m in w)
        assert scores[v]["score"] == pytest.approx(expect, abs=1e-12)
        assert 0.0 <= scores[v]["score"] <= 1.0 + 1e-12


def test_constant_metric_normalises_to_zero_not_nan():
    st = store_of([("a", "b", 0.5), ("b", "a", 0.5)])  # symmetric: every metric equal
    for v in st.nodes:
        assert all(math.isfinite(x) for x in st.norm[v].values())
        assert st.scores()[v]["score"] == 0.0


# ── full dataset against NetworkX ──────────────────────────────────────────
def test_full_graph_metrics_against_networkx(app_state):
    st = app_state.analytics
    G, H = st.G, st.H
    n = G.number_of_nodes()
    assert set(st.nodes) == set(G.nodes())
    deg = nx.degree_centrality(H)
    for v in list(st.nodes)[::37]:
        assert st.raw[v]["degree_centrality"] == pytest.approx(deg[v])
        assert st.raw[v]["in_degree"] == G.in_degree(v) and st.raw[v]["out_degree"] == G.out_degree(v)
    pr = nx.pagerank(H.reverse(copy=True), alpha=st.cfg.pagerank_alpha, weight="p", tol=1e-12, max_iter=1000)
    assert sum(raw(st, "pagerank").values()) == pytest.approx(1.0, abs=1e-9)
    for v in list(st.nodes)[::29]:
        assert st.raw[v]["pagerank"] == pytest.approx(pr[v], rel=1e-6, abs=1e-12)
    R = H.reverse(copy=True)
    for v in list(st.nodes)[::150]:
        assert st.raw[v]["closeness"] == pytest.approx(nx.closeness_centrality(R, u=v, wf_improved=True), rel=1e-9)
        assert st.raw[v]["closeness_weighted"] == pytest.approx(
            nx.closeness_centrality(R, u=v, distance="distance", wf_improved=True), rel=1e-9)
    assert -0.5 <= st.modularity <= 1.0
    for v in st.nodes:
        sc = st.default_scores[v]["score"]
        assert 0.0 <= sc <= 1.0 + 1e-12
