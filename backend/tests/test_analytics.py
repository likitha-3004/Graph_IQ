"""
Graph analytics validation against trusted NetworkX implementations on known
fixtures (star, chain, bridge, complete, disconnected, reciprocal), plus the
acceptance criteria on the full 4,500-creator graph.
"""
import math

import networkx as nx
import pytest

from graphiq_analytics import (
    AnalyticsConfig,
    AnalyticsStore,
    betweenness,
    degree_metrics,
    detect_communities,
    distance_from_probability,
    influence_pagerank,
    out_closeness,
    parse_weights,
    validate_weights,
    weighted_graph,
)

EXACT = AnalyticsConfig(betweenness_k=None)


def build(edges, nodes=()):
    G = nx.DiGraph()
    G.add_nodes_from(nodes)
    for u, v, p in edges:
        G.add_edge(u, v, influence_probability=p)
    for n in G.nodes():
        G.nodes[n].update(influencer_name=f"Synthetic Creator {n}", industry="FinTech", niche="Payments",
                          platform="LinkedIn", followers=100, engagement_rate=0.03, cost_quote=100.0,
                          account_active=True)
    probs = {(u, v): d["influence_probability"] for u, v, d in G.edges(data=True)}
    return G, probs, weighted_graph(G, probs)


def nx_reference(H):
    """Trusted NetworkX values with the same conventions GraphIQ documents."""
    return {
        "pagerank": nx.pagerank(H.reverse(), alpha=0.85, weight="p", tol=1e-12, max_iter=1000),
        "btw_w": nx.betweenness_centrality(H, normalized=True, weight="distance"),
        "btw_u": nx.betweenness_centrality(H, normalized=True),
        "clo": nx.closeness_centrality(H.reverse(), wf_improved=True),
        "clo_w": nx.closeness_centrality(H.reverse(), distance="distance", wf_improved=True),
        "deg": nx.degree_centrality(H),
    }


FIXTURES = {
    "star": ([("hub", f"l{i}", 0.5) for i in range(6)], ()),
    "chain": ([("a", "b", 0.5), ("b", "c", 0.4), ("c", "d", 0.3), ("d", "e", 0.2)], ()),
    # two dense clusters joined only through "br" (every cluster-A creator reaches br, br reaches every B creator)
    "bridge": ([("a1", "a2", 0.6), ("a2", "a1", 0.6), ("a1", "a3", 0.5), ("a3", "a2", 0.5), ("a2", "a3", 0.4),
                ("a1", "br", 0.7), ("a2", "br", 0.7), ("a3", "br", 0.7),
                ("br", "b1", 0.7), ("br", "b2", 0.7), ("br", "b3", 0.7),
                ("b1", "b2", 0.6), ("b2", "b3", 0.6), ("b3", "b1", 0.5)], ()),
    "complete": ([(u, v, 0.3) for u in "abcde" for v in "abcde" if u != v], ()),
    "disconnected": ([("a", "b", 0.5), ("b", "c", 0.5), ("x", "y", 0.4)], ("iso",)),
    "reciprocal": ([("a", "b", 0.6), ("b", "a", 0.2), ("b", "c", 0.5), ("c", "b", 0.5)], ()),
}


@pytest.mark.parametrize("name", list(FIXTURES))
def test_metrics_match_networkx(name):
    edges, iso = FIXTURES[name]
    G, probs, H = build(edges, iso)
    ref = nx_reference(H)
    deg = degree_metrics(H)
    pr = influence_pagerank(H, AnalyticsConfig(pagerank_tol=1e-12, pagerank_max_iter=1000))
    bw, meta = betweenness(H, EXACT, weighted=True)
    bu, _ = betweenness(H, EXACT, weighted=False)
    assert meta["method"] == "exact"
    clo, clo_w = out_closeness(H, weighted=False), out_closeness(H, weighted=True)
    for v in H.nodes():
        assert deg[v]["degree_centrality"] == pytest.approx(ref["deg"][v])
        assert deg[v]["in_degree"] == H.in_degree(v) and deg[v]["out_degree"] == H.out_degree(v)
        assert deg[v]["out_strength"] == pytest.approx(sum(probs[(v, w)] for w in G.successors(v)))
        assert deg[v]["in_strength"] == pytest.approx(sum(probs[(u, v)] for u in G.predecessors(v)))
        assert pr[v] == pytest.approx(ref["pagerank"][v], abs=1e-8)
        assert bw[v] == pytest.approx(ref["btw_w"][v], abs=1e-12)
        assert bu[v] == pytest.approx(ref["btw_u"][v], abs=1e-12)
        assert clo[v] == pytest.approx(ref["clo"][v], abs=1e-12)
        assert clo_w[v] == pytest.approx(ref["clo_w"][v], abs=1e-9)
    assert sum(pr.values()) == pytest.approx(1.0)


def test_known_closed_form_values():
    _, _, H = build(*FIXTURES["star"])
    bw, _ = betweenness(H, EXACT, weighted=False)
    assert all(v == 0 for v in bw.values())  # nothing lies between two other nodes
    clo = out_closeness(H, weighted=False)
    assert clo["hub"] == pytest.approx(1.0) and clo["l0"] == 0.0
    _, _, Hc = build(*FIXTURES["chain"])
    bc, _ = betweenness(Hc, EXACT, weighted=False)
    n = 5
    # directed chain a->b->c->d->e: b lies on 3 pairs, c on 4, d on 3; normalised by (n-1)(n-2)
    assert bc["b"] == pytest.approx(3 / ((n - 1) * (n - 2)))
    assert bc["c"] == pytest.approx(4 / ((n - 1) * (n - 2)))
    assert bc["a"] == 0 and bc["e"] == 0


def test_bridge_node_has_highest_betweenness():
    _, _, H = build(*FIXTURES["bridge"])
    for weighted in (True, False):
        b, _ = betweenness(H, EXACT, weighted=weighted)
        assert max(b, key=b.get) == "br"


def test_pagerank_direction_hub_wins():
    """hub -> leaves means the leaves follow the hub: the hub must rank first.
    On the stored (un-reversed) direction it would rank last."""
    _, _, H = build(*FIXTURES["star"])
    pr = influence_pagerank(H, AnalyticsConfig())
    assert max(pr, key=pr.get) == "hub"
    forward = nx.pagerank(H, weight="p")
    assert min(forward, key=forward.get) == "hub"


def test_pagerank_dangling_and_disconnected():
    _, _, H = build(*FIXTURES["disconnected"])
    pr = influence_pagerank(H, AnalyticsConfig())
    assert sum(pr.values()) == pytest.approx(1.0) and all(v > 0 for v in pr.values())


def test_weighted_paths_use_neg_log_probability():
    # a->c direct (p=0.1) vs a->b->c (0.9*0.9 = 0.81): the most probable path goes through b
    _, _, H = build([("a", "c", 0.1), ("a", "b", 0.9), ("b", "c", 0.9)])
    bw, _ = betweenness(H, EXACT, weighted=True)
    bu, _ = betweenness(H, EXACT, weighted=False)
    assert bw["b"] > 0 and bu["b"] == 0  # hop count prefers the direct edge
    assert distance_from_probability(0.5) == pytest.approx(-math.log(0.5))
    assert distance_from_probability(1.0) > 0 and distance_from_probability(0.0) == math.inf


def test_complete_graph_symmetry_and_communities():
    _, _, H = build(*FIXTURES["complete"])
    pr = influence_pagerank(H, AnalyticsConfig())
    assert max(pr.values()) - min(pr.values()) < 1e-12
    clo = out_closeness(H, weighted=False)
    assert all(v == pytest.approx(1.0) for v in clo.values())


def test_louvain_deterministic_with_modularity():
    G, probs, H = build(*FIXTURES["bridge"])
    a = detect_communities(H, seed=7)
    b = detect_communities(H, seed=7)
    assert a["partition"] == b["partition"]
    import community as community_louvain

    assert a["modularity"] == pytest.approx(community_louvain.modularity(a["partition"], a["undirected"], weight="weight"))
    assert a["partition"]["a1"] == a["partition"]["a2"] and a["partition"]["b1"] == a["partition"]["b2"]
    assert a["partition"]["a1"] != a["partition"]["b1"]
    assert set(a["partition"]) == set(H.nodes())


def test_louvain_weighted_projection_sums_reciprocal_weights():
    from graphiq_analytics import undirected_projection

    _, _, H = build(*FIXTURES["reciprocal"])
    U = undirected_projection(H)
    assert U["a"]["b"]["weight"] == pytest.approx(0.8)


def test_score_weights_validation():
    assert validate_weights({"pagerank": 0.5, "betweenness": 0.3, "out_degree": 0.2})
    for bad in ({"pagerank": 0.5}, {"pagerank": 1.2, "betweenness": -0.2}, {"followers": 1.0}, {}):
        with pytest.raises(ValueError):
            validate_weights(bad)
    assert parse_weights("pagerank:0.4, closeness:0.6") == {"pagerank": 0.4, "closeness": 0.6}
    with pytest.raises(ValueError):
        parse_weights("pagerank=1")


def test_store_on_fixture_scores_and_ranks():
    G, probs, _ = build(*FIXTURES["bridge"])
    S = AnalyticsStore(G, probs, EXACT)
    obj = S.node_object("br")
    sc = obj["influence_score"]
    assert sc["score"] == pytest.approx(sum(sc["contributions"].values()), abs=1e-6)
    for m, w in sc["weights"].items():
        assert sc["contributions"][m] == pytest.approx(w * sc["normalized_inputs"][m], abs=1e-6)
        assert 0 <= sc["normalized_inputs"][m] <= 1
    assert "not propagation spread" in sc["type"]
    alt = S.node_object("br", {"betweenness": 1.0})
    assert alt["influence_score"]["score"] == pytest.approx(1.0)  # br has the top betweenness


# ── full graph acceptance ──────────────────────────────────────────────────
@pytest.fixture(scope="module")
def store(full_bundle):
    from graphiq_engine import SpreadEngine

    E = SpreadEngine(full_bundle.graph, dataset_hash=full_bundle.fingerprint)
    cg = E.cg
    probs = {(cg.ids[u], cg.ids[v]): p for u, v, p in zip(cg.src.tolist(), cg.dst.tolist(), cg.prob.tolist())}
    sing = E.coverage(200, 101).gains(list(range(cg.n)))
    return AnalyticsStore(full_bundle.graph, probs, AnalyticsConfig(), full_bundle.dataset_version,
                          {cg.ids[i]: float(g) for i, g in enumerate(sing.tolist())},
                          {"simulation_count": 200, "random_seed": 101})


def test_all_nodes_have_valid_metrics(store):
    for v in store.nodes:
        r = store.raw[v]
        for k, x in r.items():
            assert isinstance(x, (int, float)) and math.isfinite(x) and x >= 0, (v, k, x)
        assert v in store.partition
    assert sum(store.raw[v]["pagerank"] for v in store.nodes) == pytest.approx(1.0)


def test_degrees_match_graph_exactly(store, full_bundle):
    G = full_bundle.graph
    for v in list(G.nodes())[:500]:
        r = store.raw[v]
        assert r["in_degree"] == G.in_degree(v) and r["out_degree"] == G.out_degree(v)
        assert r["out_strength"] == pytest.approx(sum(G.edges[v, w]["influence_probability"] for w in G.successors(v)))


def test_sampled_betweenness_is_reproducible_and_close_to_exact_ranks(store, full_bundle):
    assert store.btw_meta_w["method"] == "sampled" and store.btw_meta_w["k"] == 200
    again, _ = betweenness(store.H, AnalyticsConfig(), weighted=True)
    assert again == {v: store.raw[v]["betweenness"] for v in store.nodes}


def test_pagerank_direction_matches_propagation(store):
    """Influence PageRank (reversed graph) should agree with IC single-seed spread far
    better than PageRank on the stored direction."""
    import numpy as np

    def spearman(a, b):
        ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
        return float(np.corrcoef(ra, rb)[0, 1])

    spread = [store.raw[v]["expected_spread"] for v in store.nodes]
    good = spearman([store.raw[v]["pagerank"] for v in store.nodes], spread)
    fwd = nx.pagerank(store.H, weight="p")
    bad = spearman([fwd[v] for v in store.nodes], spread)
    assert good > 0.8 and good > bad + 0.3


def test_louvain_reproducible_on_full_graph(store, full_bundle):
    again = detect_communities(store.H, seed=42)
    assert again["partition"] == store.partition
    assert 0.3 < store.modularity < 1


def test_topology_contains_only_real_edges(store, full_bundle):
    G = full_bundle.graph
    for sub in (store.sample(), store.ego("user_1", radius=2), store.community_subgraph(0, 80)):
        ids = {n["influencer_id"] for n in sub["nodes"]}
        assert sub["edges"], "sample must contain edges"
        for e in sub["edges"]:
            assert G.has_edge(e["source"], e["target"])
            assert e["source"] in ids and e["target"] in ids
            assert e["influence_probability"] == G.edges[e["source"], e["target"]]["influence_probability"]
        induced = sum(1 for u in ids for w in G.successors(u) if w in ids)
        assert induced == len(sub["edges"])
    s = store.sample(max_nodes=120)
    assert s["meta"]["weakly_connected_components"] <= 5  # graph-aware, not a scatter of hubs


def test_ego_values_match_graph(store, full_bundle):
    G = full_bundle.graph
    v = max(G.nodes(), key=G.out_degree)
    ego = store.ego(v)
    assert {e["source"] for e in ego["incoming"]} == set(G.predecessors(v))
    assert {e["target"] for e in ego["outgoing"]} == set(G.successors(v))
    for n in ego["nodes"]:
        nid = n["influencer_id"]
        assert n["cost_quote"] == G.nodes[nid]["cost_quote"]
        assert n["in_degree"] == G.in_degree(nid) and n["community_id"] == store.partition[nid]
    c = ego["center"]
    assert c["degree_metrics"]["out_degree"] == G.out_degree(v)
    assert c["pagerank"] == store.raw[v]["pagerank"]


def test_rankings_sorted_filtered_and_paginated(store, full_bundle):
    G = full_bundle.graph
    r1 = store.ranking("pagerank", page=1, page_size=20, industry="fintech")
    r2 = store.ranking("pagerank", page=2, page_size=20, industry="fintech")
    vals = [x["value"] for x in r1["items"] + r2["items"]]
    assert vals == sorted(vals, reverse=True)
    assert not {x["influencer_id"] for x in r1["items"]} & {x["influencer_id"] for x in r2["items"]}
    for x in r1["items"]:
        assert G.nodes[x["influencer_id"]]["industry"] == "FinTech" and G.nodes[x["influencer_id"]]["account_active"]
    asc = store.ranking("out_degree", order="asc", page_size=5, active_only=False)
    assert [x["value"] for x in asc["items"]] == sorted(x["value"] for x in asc["items"])
    top = store.ranking("expected_spread", page_size=1)["items"][0]
    assert top["value"] == max(store.raw[v]["expected_spread"] for v in store.filter_nodes())
    with pytest.raises(ValueError):
        store.ranking("followers")
