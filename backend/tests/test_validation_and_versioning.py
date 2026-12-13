"""Validation catches each defect; determinism and fingerprinting."""
import os

import numpy as np
import pandas as pd
import pytest

from graphiq_data import (
    GenerationConfig,
    build_graph,
    fingerprint_bytes,
    frames_to_csv_bytes,
    generate_dataset,
    load_validated_graph,
    validate_dataset,
    write_dataset,
)


def _status(nodes, edges, cfg, name, with_graph=False):
    G = build_graph(nodes, edges) if with_graph else None
    return validate_dataset(nodes, edges, cfg, G).get(name).status


def test_clean_small_dataset_passes(small_data, small_cfg):
    nodes, edges, G = small_data
    report = validate_dataset(nodes, edges, small_cfg, G)
    assert report.ok, report.summary()


@pytest.mark.parametrize("mutate,check", [
    (lambda n, e: (pd.concat([n, n.iloc[[0]]]), e), "duplicate_nodes"),
    (lambda n, e: (n, pd.concat([e, e.iloc[[0]]])), "duplicate_edges"),
    (lambda n, e: (n, e.assign(target=e["target"].where(e.index != e.index[0], "ghost"))), "unknown_targets"),
    (lambda n, e: (n, e.assign(source=e["source"].where(e.index != e.index[0], "ghost"))), "unknown_sources"),
    (lambda n, e: (n, e.assign(target=e["target"].where(e.index != e.index[0], e["source"]))), "self_loops"),
    (lambda n, e: (n.assign(followers=n["followers"].astype(float).where(n.index != 0, np.nan)), e), "node_missing_values"),
    (lambda n, e: (n, e.assign(influence_probability=e["influence_probability"].where(e.index != e.index[0], 1.5))), "probability_in_unit_interval"),
    (lambda n, e: (n, e.assign(influence_probability=np.round(np.random.default_rng(0).uniform(0.01, 0.1, len(e)), 6))), "probability_derived_from_attributes"),
    (lambda n, e: (n.assign(cost_quote=n["cost_quote"].where(n.index != 0, -5.0)), e), "cost_positive"),
    (lambda n, e: (n.assign(cost_quote=5000.0), e), "cost_not_floored"),
    (lambda n, e: (n.assign(niche=n["niche"].where(n.index != 0, "LinkedIn")), e), "b2b_taxonomy"),
    (lambda n, e: (n.assign(engagement_rate=n["engagement_rate"].where(n.index != 0, 3.0)), e), "node_numeric_validity"),
    (lambda n, e: (n, e.assign(response_rate=e["response_rate"].where(e.index != e.index[0], 2.0))), "edge_numeric_validity"),
])
def test_each_defect_is_detected(small_data, small_cfg, mutate, check):
    nodes, edges, _ = small_data
    n2, e2 = mutate(nodes.copy(), edges.copy())
    assert _status(n2.reset_index(drop=True), e2.reset_index(drop=True), small_cfg, check) == "fail"


def test_id_ordered_dag_is_rejected(small_data, small_cfg):
    """Rebuild the legacy defect: every edge from lower to higher id."""
    nodes, edges, _ = small_data
    pos = {nid: i for i, nid in enumerate(nodes["influencer_id"])}
    flip = edges["source"].map(pos) > edges["target"].map(pos)
    e2 = edges.copy()
    e2.loc[flip, ["source", "target"]] = e2.loc[flip, ["target", "source"]].to_numpy()
    e2 = e2.drop_duplicates(["source", "target"]).reset_index(drop=True)
    report = validate_dataset(nodes, e2, None, build_graph(nodes, e2))
    assert report.get("no_id_order_artifact").status == "fail"
    assert report.get("not_artificial_dag").status == "fail"


def test_deterministic_regeneration():
    cfg = GenerationConfig(seed=11, n_nodes=250)
    n1, e1 = generate_dataset(cfg)
    n2, e2 = generate_dataset(cfg)
    pd.testing.assert_frame_equal(n1, n2)
    pd.testing.assert_frame_equal(e1, e2)
    b1 = frames_to_csv_bytes(n1, e1)
    b2 = frames_to_csv_bytes(n2, e2)
    assert fingerprint_bytes(*b1, cfg.to_json()) == fingerprint_bytes(*b2, cfg.to_json())


def test_seed_changes_data_and_fingerprint():
    a = GenerationConfig(seed=1, n_nodes=200)
    b = GenerationConfig(seed=2, n_nodes=200)
    fa = fingerprint_bytes(*frames_to_csv_bytes(*generate_dataset(a)), a.to_json())
    fb = fingerprint_bytes(*frames_to_csv_bytes(*generate_dataset(b)), b.to_json())
    assert fa != fb


def test_fingerprint_sensitive_to_data_and_config_but_not_line_endings(small_data, small_cfg):
    nodes, edges, _ = small_data
    nb, eb = frames_to_csv_bytes(nodes, edges)
    base = fingerprint_bytes(nb, eb, small_cfg.to_json())
    assert fingerprint_bytes(nb.replace(b"\n", b"\r\n"), eb.replace(b"\n", b"\r\n"), small_cfg.to_json()) == base
    changed_cfg = small_cfg.replace(probability={**small_cfg.to_dict()["probability"], "p_max": 0.2})
    assert fingerprint_bytes(nb, eb, changed_cfg.to_json()) != base
    e2 = edges.copy()
    e2.loc[e2.index[0], "interaction_count"] += 1
    assert fingerprint_bytes(*frames_to_csv_bytes(nodes, e2), small_cfg.to_json()) != base


def test_write_backs_up_and_load_verifies(tmp_path, small_cfg):
    nodes, edges = generate_dataset(small_cfg)
    meta, backup = write_dataset(str(tmp_path), nodes, edges, small_cfg, "passed", str(tmp_path / "bk"))
    assert backup is None  # nothing existed yet
    bundle = load_validated_graph(str(tmp_path), strict=True)
    assert bundle.fingerprint == meta.fingerprint and bundle.fingerprint_verified
    md = bundle.metadata()
    assert md["num_nodes"] == len(nodes) and md["generation_seed"] == small_cfg.seed
    assert md["validation_status"] in ("passed", "passed_with_warnings")

    other = small_cfg.replace(seed=99)
    n2, e2 = generate_dataset(other)
    _, backup = write_dataset(str(tmp_path), n2, e2, other, "passed", str(tmp_path / "bk"))
    assert backup and os.path.exists(os.path.join(backup, "b2b_nodes.csv"))

    # tamper with the edges without updating metadata -> fingerprint no longer verified
    p = tmp_path / "b2b_edges.csv"
    p.write_text(p.read_text().replace(",Peer Referral,", ",Audience Engagement,", 1))
    assert not load_validated_graph(str(tmp_path), strict=False).fingerprint_verified


def test_full_dataset_passes_and_reproduces_from_metadata(full_bundle):
    assert full_bundle.validation.ok, full_bundle.validation.summary()
    assert full_bundle.fingerprint_verified
    cfg = full_bundle.config
    nodes, edges = generate_dataset(cfg)
    fp = fingerprint_bytes(*frames_to_csv_bytes(nodes, edges), cfg.to_json())
    assert fp == full_bundle.fingerprint
