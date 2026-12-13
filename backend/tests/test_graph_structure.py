"""Graph direction, reciprocity and structural statistics."""
import networkx as nx
import numpy as np

from graphiq_data import build_graph, compute_graph_stats


def _low_to_high_share(G):
    pos = {n: i for i, n in enumerate(G.nodes())}
    return np.mean([pos[u] < pos[v] for u, v in G.edges()])


def test_edges_do_not_follow_id_order(small_data, full_bundle):
    _, _, G = small_data
    assert 0.35 <= _low_to_high_share(G) <= 0.65
    assert 0.4 <= _low_to_high_share(full_bundle.graph) <= 0.6


def test_graph_is_not_a_dag(full_bundle):
    assert not nx.is_directed_acyclic_graph(full_bundle.graph)


def test_direction_semantics_popular_sources_have_high_out_degree(full_bundle):
    """Edge u->v = v follows u, so creators with big audiences are followed by
    more creators (high out-degree), while in-degree stays moderate."""
    G = full_bundle.graph
    nodes = full_bundle.nodes
    outdeg = np.array([G.out_degree(n) for n in nodes["influencer_id"]])
    assert np.corrcoef(np.log(nodes["followers"]), outdeg)[0, 1] > 0.4
    indeg = np.array([G.in_degree(n) for n in nodes["influencer_id"]])
    assert outdeg.max() > 3 * indeg.max() / 2


def test_reciprocal_relationships_exist_but_are_not_universal(small_data, full_bundle):
    _, _, G = small_data
    assert 0.05 < nx.reciprocity(G) < 0.6
    r = nx.reciprocity(full_bundle.graph)
    assert 0.15 < r < 0.40


def test_in_degree_is_not_constant(full_bundle):
    indeg = np.array([d for _, d in full_bundle.graph.in_degree()])
    assert (indeg == np.bincount(indeg).argmax()).mean() < 0.5
    assert len(set(indeg.tolist())) > 5


def test_isolated_nodes_kept(full_bundle):
    G = full_bundle.graph
    assert G.number_of_nodes() == len(full_bundle.nodes) == 4500
    assert nx.number_of_isolates(G) >= 0  # kept as nodes, never dropped


def test_graph_statistics_full(full_bundle):
    s = compute_graph_stats(full_bundle.graph)
    assert s["num_nodes"] == 4500
    assert 15_000 <= s["num_edges"] <= 21_000
    assert s["is_dag"] is False
    assert s["weakly_connected_components"]["largest_share"] > 0.9
    assert s["strongly_connected_components"]["count"] > 1
    assert 0 < s["density"] < 0.01
    assert set(s["edge_probability"]) >= {"min", "median", "max"}
    assert "industry_distribution" in s and "platform_distribution" in s


def test_builder_keeps_attributes_and_aliases(small_data):
    nodes, edges, _ = small_data
    G = build_graph(nodes, edges)
    u, v = edges.iloc[0]["source"], edges.iloc[0]["target"]
    d = G.edges[u, v]
    assert d["weight"] == d["influence_probability"]
    assert d["overlap"] == d["audience_overlap"]
    nd = G.nodes[u]
    assert nd["cost"] == nd["cost_quote"] and nd["active"] == nd["account_active"]
    assert isinstance(nd["followers"], int)  # native types, JSON-serialisable


def test_builder_on_tiny_hand_made_graph():
    import pandas as pd

    nodes = pd.DataFrame({
        "influencer_id": ["a", "b", "c"], "influencer_name": ["Synthetic Creator A", "B", "C"],
        "industry": ["FinTech"] * 3, "niche": ["Payments"] * 3, "platform": ["LinkedIn"] * 3,
        "followers": [10, 20, 30], "engagement_rate": [0.01] * 3, "growth_percentage": [1.0, -2.0, 0.0],
        "activity_reach": [1, 2, 3], "post_count": [1, 1, 1], "years_active": [1, 1, 1],
        "cost_quote": [100.0, 200.0, 300.0], "account_active": [True, True, False],
    })
    edges = pd.DataFrame({
        "source": ["a", "b"], "target": ["b", "a"], "interaction_frequency": [1.0, 1.0],
        "interaction_count": [5, 5], "collaboration_count": [0, 1], "response_rate": [0.5, 0.5],
        "relationship_duration": [100, 100], "relationship_type": ["Peer Referral", "Content Collaboration"],
        "last_interaction": [3, 3], "audience_overlap": [0.1, 0.1], "influence_probability": [0.05, 0.06],
    })
    G = build_graph(nodes, edges)
    assert G.has_edge("a", "b") and G.has_edge("b", "a") and not G.has_edge("a", "c")
    assert "c" in G and G.degree("c") == 0  # isolated creator preserved
    assert nx.reciprocity(G) == 1.0
