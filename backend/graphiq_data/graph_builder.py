"""
The single graph construction path for GraphIQ.

Every algorithm (API, scripts, tests) must obtain its graph from
``build_graph`` or ``load_validated_graph`` so they all consume the same
validated structure.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

import networkx as nx
import pandas as pd

from .config import SCHEMA_VERSION, GenerationConfig
from .io import dataset_version, fingerprint_files, read_frames, read_metadata
from .schema import EDGE_ALIASES, EDGE_COLUMNS, NODE_ALIASES, NODE_COLUMNS
from .stats import compute_graph_stats
from .validation import ValidationReport, validate_dataset


class DataValidationError(RuntimeError):
    def __init__(self, report: ValidationReport):
        self.report = report
        names = ", ".join(c.name for c in report.failures)
        super().__init__(f"Dataset failed validation: {names}")


def _native_records(df: pd.DataFrame) -> list:
    """DataFrame rows as dicts of plain Python values (JSON-serialisable)."""
    return df.astype(object).to_dict("records")


def build_graph(nodes: pd.DataFrame, edges: pd.DataFrame, add_aliases: bool = True) -> nx.DiGraph:
    """
    Build the directed influence graph. Edge u -> v: influence flows from u to v.
    All CSV columns are kept as attributes; schema 1.x aliases (cost, weight,
    overlap, ...) are added for the existing optimizers when ``add_aliases``.
    Isolated creators are kept as nodes.
    """
    G = nx.DiGraph(schema_version=SCHEMA_VERSION)
    node_cols = [c for c in NODE_COLUMNS if c in nodes.columns]
    recs = _native_records(nodes[node_cols])
    if add_aliases:
        for rec in recs:
            for alias, col in NODE_ALIASES.items():
                if col in rec:
                    rec[alias] = rec[col]
    G.add_nodes_from((rec["influencer_id"], rec) for rec in recs)

    edge_cols = [c for c in EDGE_COLUMNS if c in edges.columns]
    attr_cols = [c for c in edge_cols if c not in ("source", "target")]
    erecs = _native_records(edges[attr_cols])
    if add_aliases:
        for rec in erecs:
            for alias, col in EDGE_ALIASES.items():
                if col in rec:
                    rec[alias] = rec[col]
    G.add_edges_from(zip(edges["source"].astype(str), edges["target"].astype(str), erecs))
    return G


@dataclass
class DatasetBundle:
    graph: nx.DiGraph
    nodes: pd.DataFrame
    edges: pd.DataFrame
    validation: ValidationReport
    config: Optional[GenerationConfig]
    fingerprint: str
    fingerprint_verified: bool
    stored_metadata: Optional[dict]
    stats: dict = field(default_factory=dict)

    @property
    def dataset_version(self) -> str:
        return dataset_version(self.fingerprint)

    def metadata(self) -> dict:
        meta = self.stored_metadata or {}
        return {
            "schema_version": SCHEMA_VERSION,
            "dataset_version": self.dataset_version,
            "fingerprint": self.fingerprint,
            "fingerprint_verified": self.fingerprint_verified,
            "num_nodes": self.graph.number_of_nodes(),
            "num_edges": self.graph.number_of_edges(),
            "generation_seed": meta.get("generation_seed"),
            "generated_at": meta.get("generated_at"),
            "validation_status": self.validation.status,
            "validation_failed": [c.name for c in self.validation.failures],
            "validation_warnings": [c.name for c in self.validation.warnings],
            "synthetic": True,
            "edge_semantics": "source -> target: target follows/engages with source; influence flows source to target",
        }


def load_validated_graph(data_dir: str, strict: bool = True) -> DatasetBundle:
    """
    Read the CSVs in ``data_dir``, validate them, build the graph and verify
    the fingerprint against ``dataset_metadata.json``.
    strict=True raises DataValidationError when any check fails.
    """
    nodes, edges = read_frames(data_dir)
    stored = read_metadata(data_dir)
    cfg = GenerationConfig.from_dict(stored["config"]) if stored and stored.get("config") else None
    config_json = cfg.to_json() if cfg else ""
    G = build_graph(nodes, edges)
    report = validate_dataset(nodes, edges, cfg, G)
    fp = fingerprint_files(data_dir, config_json)
    verified = bool(stored and stored.get("fingerprint") == fp)
    report.add(
        "fingerprint_matches_metadata",
        verified,
        "files match dataset_metadata.json" if verified else "files changed since generation, or metadata missing",
        fp[:12],
        severity="warn",
    )
    if strict and not report.ok:
        raise DataValidationError(report)
    bundle = DatasetBundle(G, nodes, edges, report, cfg, fp, verified, stored)
    bundle.stats = compute_graph_stats(G)
    return bundle


def default_data_dir() -> str:
    """backend/ (where the CSVs live), overridable with GRAPHIQ_DATA_DIR."""
    return os.getenv("GRAPHIQ_DATA_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
