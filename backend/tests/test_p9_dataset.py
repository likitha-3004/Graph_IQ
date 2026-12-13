"""
Phase 9 — dataset validation read straight from the CSV files with pandas
(not through graphiq_data.validation), for the committed 4,500-node dataset
and for a small freshly generated fixture.
"""
import json
import os

import networkx as nx
import numpy as np
import pandas as pd
import pytest

from graphiq_data import GenerationConfig, build_graph, generate_dataset
from graphiq_data.config import B2B_TAXONOMY, PLATFORMS, RELATIONSHIP_TYPES

ALL_NICHES = {n for ns in B2B_TAXONOMY.values() for n in ns}


@pytest.fixture(scope="module")
def full_frames(backend_dir):
    nodes = pd.read_csv(os.path.join(backend_dir, "b2b_nodes.csv"), dtype={"influencer_id": str})
    edges = pd.read_csv(os.path.join(backend_dir, "b2b_edges.csv"), dtype={"source": str, "target": str})
    with open(os.path.join(backend_dir, "dataset_metadata.json")) as f:
        meta = json.load(f)
    return nodes, edges, meta


@pytest.fixture(scope="module")
def small_frames():
    nodes, edges = generate_dataset(GenerationConfig(seed=11, n_nodes=250))
    return nodes, edges


def frames(request, which):
    return request.getfixturevalue("full_frames" if which == "full" else "small_frames")[:2]


WHICH = ["full", "small"]


@pytest.mark.parametrize("which", WHICH)
def test_unique_node_ids_and_edge_records(request, which):
    nodes, edges = frames(request, which)
    assert nodes["influencer_id"].is_unique
    assert not nodes["influencer_id"].isna().any()
    assert not edges.duplicated(["source", "target"]).any()          # one record per directed pair


@pytest.mark.parametrize("which", WHICH)
def test_edge_endpoints_exist_and_no_self_loops(request, which):
    nodes, edges = frames(request, which)
    ids = set(nodes["influencer_id"])
    assert edges["source"].isin(ids).all() and edges["target"].isin(ids).all()
    assert (edges["source"] != edges["target"]).all()


@pytest.mark.parametrize("which", WHICH)
def test_direction_is_preserved_in_the_graph(request, which):
    nodes, edges = frames(request, which)
    G = build_graph(nodes, edges)
    pairs = set(zip(edges["source"], edges["target"]))
    assert G.number_of_edges() == len(pairs)
    for u, v in list(pairs)[:2000]:
        assert G.has_edge(u, v)
        if (v, u) not in pairs:
            assert not G.has_edge(v, u)                                # direction not symmetrised
    # stored probability travels with its direction
    row = edges.iloc[0]
    assert G[row["source"]][row["target"]]["influence_probability"] == pytest.approx(row["influence_probability"])


@pytest.mark.parametrize("which", WHICH)
def test_probabilities_and_costs_valid(request, which):
    nodes, edges = frames(request, which)
    p = edges["influence_probability"].to_numpy(float)
    assert np.isfinite(p).all() and (p > 0).all() and (p <= 1).all()
    c = nodes["cost_quote"].to_numpy(float)
    assert np.isfinite(c).all() and (c > 0).all()
    for col in ("response_rate", "audience_overlap", "engagement_rate"):
        df = edges if col in edges else nodes
        v = df[col].to_numpy(float)
        assert ((v >= 0) & (v <= 1)).all(), col
    assert (nodes["followers"] >= 0).all() and (edges["interaction_count"] >= 0).all()


@pytest.mark.parametrize("which", WHICH)
def test_niche_platform_and_relationship_attributes(request, which):
    nodes, edges = frames(request, which)
    assert set(nodes["niche"]) <= ALL_NICHES
    assert set(nodes["platform"]) <= set(PLATFORMS)
    assert not set(nodes["niche"]) & set(PLATFORMS)                   # a niche is never a platform name
    for _, r in nodes.iterrows():                                      # niche belongs to its industry
        assert r["niche"] in B2B_TAXONOMY[r["industry"]]
    assert set(edges["relationship_type"]) <= set(RELATIONSHIP_TYPES)


@pytest.mark.parametrize("which", WHICH)
def test_negative_growth_preserved(request, which):
    nodes, _ = frames(request, which)
    g = nodes["growth_percentage"]
    assert (g < 0).any() and (g > 0).any()
    G = build_graph(*frames(request, which))
    neg = nodes.loc[g < 0, "influencer_id"].iloc[0]
    assert G.nodes[neg]["growth_percentage"] < 0                       # not clipped on load


def test_generation_is_deterministic_and_seed_sensitive():
    a_n, a_e = generate_dataset(GenerationConfig(seed=11, n_nodes=250))
    b_n, b_e = generate_dataset(GenerationConfig(seed=11, n_nodes=250))
    c_n, _ = generate_dataset(GenerationConfig(seed=12, n_nodes=250))
    pd.testing.assert_frame_equal(a_n, b_n)
    pd.testing.assert_frame_equal(a_e, b_e)
    assert not a_n.equals(c_n)


def test_full_dataset_statistics_match_metadata_and_api(full_frames, client):
    nodes, edges, meta = full_frames
    G = nx.DiGraph()
    G.add_nodes_from(nodes["influencer_id"])
    G.add_edges_from(zip(edges["source"], edges["target"]))
    assert len(nodes) == meta["num_nodes"] == G.number_of_nodes() == 4500
    assert len(edges) == meta["num_edges"] == G.number_of_edges()
    stats = client.get("/api/v1/graph/stats").json()
    flat = json.dumps(stats)
    assert str(G.number_of_nodes()) in flat and str(G.number_of_edges()) in flat
    density = G.number_of_edges() / (G.number_of_nodes() * (G.number_of_nodes() - 1))
    assert 0 < density < 0.01
    assert 0 < nx.reciprocity(G) < 1                                    # some, not all, ties are mutual
    assert not nx.is_directed_acyclic_graph(G)
    in_deg = [d for _, d in G.in_degree()]
    assert len(set(in_deg)) > 5                                         # not the old constant in-degree


def test_full_dataset_fingerprint_matches_metadata(full_bundle, full_frames):
    _, _, meta = full_frames
    assert full_bundle.fingerprint == meta["fingerprint"]
