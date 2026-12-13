"""Dataset generation: schema, B2B taxonomy, attribute validity."""
import numpy as np

from graphiq_data.config import B2B_TAXONOMY, PLATFORMS
from graphiq_data.schema import EDGE_COLUMNS, NODE_COLUMNS


def test_schema_columns(small_data):
    nodes, edges, _ = small_data
    assert list(nodes.columns) == list(NODE_COLUMNS)
    assert list(edges.columns) == list(EDGE_COLUMNS)
    assert "sentiment" not in nodes.columns and "sentiment" not in edges.columns
    assert "weight" not in edges.columns  # replaced by the derived influence_probability


def test_ids_unique_and_names_synthetic(small_data):
    nodes, _, _ = small_data
    assert nodes["influencer_id"].is_unique
    assert nodes["influencer_name"].str.startswith("Synthetic Creator ").all()


def test_b2b_niches_and_separate_platform(small_data):
    nodes, _, _ = small_data
    for ind, niche in zip(nodes["industry"], nodes["niche"]):
        assert niche in B2B_TAXONOMY[ind]
    assert set(nodes["platform"]) <= set(PLATFORMS)
    assert not set(nodes["niche"]) & set(PLATFORMS)
    assert not set(nodes["industry"]) & set(PLATFORMS)


def test_numeric_validity(small_data):
    nodes, edges, _ = small_data
    assert (nodes["followers"] > 0).all()
    assert nodes["engagement_rate"].between(0, 1, inclusive="right").all()
    assert (nodes["post_count"] >= 0).all() and (nodes["activity_reach"] >= 0).all()
    assert (nodes["cost_quote"] > 0).all() and np.isfinite(nodes["cost_quote"]).all()
    assert edges["response_rate"].between(0, 1).all()
    assert edges["audience_overlap"].between(0, 1).all()
    assert (edges["interaction_frequency"] > 0).all()
    assert (edges["relationship_duration"] > 0).all()
    assert (edges["interaction_count"] >= 1).all()
    assert not nodes.isna().any().any() and not edges.isna().any().any()


def test_negative_growth_and_inactive_preserved(full_bundle):
    nodes = full_bundle.nodes
    assert (nodes["growth_percentage"] < 0).sum() > 0
    assert (~nodes["account_active"].astype(bool)).sum() > 0


def test_interaction_attributes_are_mutually_consistent(full_bundle):
    e = full_bundle.edges
    # attributes come from one latent tie strength, so they co-vary
    assert e["interaction_frequency"].corr(e["response_rate"]) > 0.2
    assert e["collaboration_count"].corr(e["relationship_duration"]) > 0.1
    # interaction_count ~ frequency * weeks
    expected = e["interaction_frequency"] * e["relationship_duration"] / 7
    assert np.corrcoef(np.log1p(expected), np.log1p(e["interaction_count"]))[0, 1] > 0.8
