"""
Automated integrity checks for the GraphIQ dataset.

Each check yields a status:
  fail  -> the data must not be used (the API refuses to start in strict mode)
  warn  -> usable, but a modelling assumption looks off
  pass  -> fine
  info  -> descriptive statistic, no judgement
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

import networkx as nx
import numpy as np
import pandas as pd

from .config import B2B_TAXONOMY, PLATFORMS, RELATIONSHIP_TYPES, GenerationConfig
from .probability import influence_probability
from .schema import EDGE_COLUMNS, NODE_COLUMNS


@dataclass
class Check:
    name: str
    status: str  # pass | warn | fail | info
    detail: str
    value: object = None

    def to_dict(self) -> dict:
        v = self.value
        if isinstance(v, (np.integer,)):
            v = int(v)
        elif isinstance(v, (np.floating,)):
            v = float(v)
        return {"name": self.name, "status": self.status, "detail": self.detail, "value": v}


@dataclass
class ValidationReport:
    checks: List[Check] = field(default_factory=list)

    def add(self, name: str, ok: bool, detail: str, value=None, severity: str = "fail") -> None:
        self.checks.append(Check(name, "pass" if ok else severity, detail, value))

    def info(self, name: str, detail: str, value=None) -> None:
        self.checks.append(Check(name, "info", detail, value))

    @property
    def failures(self) -> List[Check]:
        return [c for c in self.checks if c.status == "fail"]

    @property
    def warnings(self) -> List[Check]:
        return [c for c in self.checks if c.status == "warn"]

    @property
    def status(self) -> str:
        if self.failures:
            return "failed"
        if self.warnings:
            return "passed_with_warnings"
        return "passed"

    @property
    def ok(self) -> bool:
        return not self.failures

    def get(self, name: str) -> Optional[Check]:
        return next((c for c in self.checks if c.name == name), None)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "failed": [c.name for c in self.failures],
            "warnings": [c.name for c in self.warnings],
            "checks": [c.to_dict() for c in self.checks],
        }

    def summary(self) -> str:
        lines = [f"Validation: {self.status.upper()}"]
        for c in self.checks:
            lines.append(f"  [{c.status:4}] {c.name}: {c.detail}")
        return "\n".join(lines)


def _is_int_series(s: pd.Series) -> bool:
    return pd.api.types.is_integer_dtype(s) or (
        pd.api.types.is_float_dtype(s) and np.all(np.mod(s.dropna(), 1) == 0)
    )


def validate_dataset(
    nodes: pd.DataFrame,
    edges: pd.DataFrame,
    cfg: Optional[GenerationConfig] = None,
    graph: Optional[nx.DiGraph] = None,
) -> ValidationReport:
    r = ValidationReport()

    # ── schema ────────────────────────────────────────────────────────────
    miss_n = [c for c in NODE_COLUMNS if c not in nodes.columns]
    miss_e = [c for c in EDGE_COLUMNS if c not in edges.columns]
    r.add("node_schema", not miss_n, f"missing columns: {miss_n}" if miss_n else "all node columns present")
    r.add("edge_schema", not miss_e, f"missing columns: {miss_e}" if miss_e else "all edge columns present")
    if miss_n or miss_e:
        return r  # later checks need the columns
    r.add(
        "no_sentiment_without_data",
        "sentiment" not in nodes.columns and "sentiment" not in edges.columns,
        "no sentiment column (no text data exists to support one)",
        severity="warn",
    )

    # ── nodes ─────────────────────────────────────────────────────────────
    ids = nodes["influencer_id"]
    dup_nodes = int(ids.duplicated().sum())
    r.add("duplicate_nodes", dup_nodes == 0, f"{dup_nodes} duplicate influencer_id values", dup_nodes)
    n_missing = int(nodes[list(NODE_COLUMNS)].isna().sum().sum())
    r.add("node_missing_values", n_missing == 0, f"{n_missing} missing node values", n_missing)

    num_problems = []
    if not _is_int_series(nodes["followers"]) or (nodes["followers"] <= 0).any():
        num_problems.append("followers must be positive integers")
    if ((nodes["engagement_rate"] <= 0) | (nodes["engagement_rate"] > 1)).any():
        num_problems.append("engagement_rate must be in (0, 1]")
    for col in ("activity_reach", "post_count"):
        if not _is_int_series(nodes[col]) or (nodes[col] < 0).any():
            num_problems.append(f"{col} must be non-negative integers")
    if not _is_int_series(nodes["years_active"]) or (nodes["years_active"] < 1).any():
        num_problems.append("years_active must be integers >= 1")
    for col in ("growth_percentage", "engagement_rate", "cost_quote"):
        if not np.isfinite(pd.to_numeric(nodes[col], errors="coerce")).all():
            num_problems.append(f"{col} has non-finite values")
    r.add("node_numeric_validity", not num_problems, "; ".join(num_problems) or "all numeric node fields valid")

    act = nodes["account_active"]
    bool_ok = pd.api.types.is_bool_dtype(act) or set(act.dropna().astype(str).str.lower()) <= {"true", "false"}
    r.add("account_active_boolean", bool_ok, "account_active is boolean")
    n_inactive = int((~act.astype(bool)).sum()) if bool_ok else -1
    r.info("inactive_accounts", f"{n_inactive} inactive accounts flagged", n_inactive)

    costs = pd.to_numeric(nodes["cost_quote"], errors="coerce")
    bad_cost = int(((costs <= 0) | ~np.isfinite(costs)).sum())
    r.add("cost_positive", bad_cost == 0, f"{bad_cost} non-positive or invalid costs", bad_cost)
    min_cost = float(costs.min()) if len(costs) else 0.0
    share_at_min = float((costs == min_cost).mean()) if len(costs) else 0.0
    max_share = cfg.cost.max_share_at_min if cfg else 0.05
    r.add(
        "cost_not_floored",
        share_at_min <= max_share,
        f"{share_at_min:.1%} of creators at the minimum cost {min_cost:,.2f} (limit {max_share:.0%})",
        round(share_at_min, 4),
    )
    cv = float(costs.std() / costs.mean()) if len(costs) and costs.mean() > 0 else 0.0
    r.add("cost_variation", cv >= 0.3, f"coefficient of variation {cv:.2f} (want >= 0.30)", round(cv, 3), severity="warn")

    valid_pairs = {(i, n) for i, ns in B2B_TAXONOMY.items() for n in ns}
    pairs = set(zip(nodes["industry"], nodes["niche"]))
    bad_tax = sorted(f"{i} / {n}" for i, n in pairs - valid_pairs)
    r.add("b2b_taxonomy", not bad_tax, f"unknown industry/niche pairs: {bad_tax[:5]}" if bad_tax else "every niche belongs to its B2B industry")
    bad_plat = sorted(set(nodes["platform"]) - set(PLATFORMS))
    r.add("platform_values", not bad_plat, f"unknown platforms: {bad_plat}" if bad_plat else "platforms valid")
    plat_in_niche = sorted(set(nodes["niche"]) & set(PLATFORMS)) + sorted(set(nodes["industry"]) & set(PLATFORMS))
    r.add("platform_separate_from_niche", not plat_in_niche, f"platform names used as niche/industry: {plat_in_niche}" if plat_in_niche else "platform kept separate from industry and niche")
    top_niche_share = float(nodes["niche"].value_counts(normalize=True).max()) if len(nodes) else 0.0
    r.add("niche_balance", top_niche_share <= 0.5, f"largest niche holds {top_niche_share:.1%} of creators", round(top_niche_share, 4), severity="warn")
    r.info("industry_distribution", "creators per industry", nodes["industry"].value_counts().to_dict())
    r.info("niche_distribution", "creators per niche", nodes["niche"].value_counts().to_dict())
    r.info("platform_distribution", "creators per platform", nodes["platform"].value_counts().to_dict())
    neg_growth = int((nodes["growth_percentage"] < 0).sum())
    r.info("negative_growth", f"{neg_growth} creators with negative growth (kept as-is)", neg_growth)

    # ── edges ─────────────────────────────────────────────────────────────
    e_missing = int(edges[list(EDGE_COLUMNS)].isna().sum().sum())
    r.add("edge_missing_values", e_missing == 0, f"{e_missing} missing edge values", e_missing)
    dup_edges = int(edges.duplicated(["source", "target"]).sum())
    r.add("duplicate_edges", dup_edges == 0, f"{dup_edges} duplicate (source, target) pairs", dup_edges)
    self_loops = int((edges["source"] == edges["target"]).sum())
    r.add("self_loops", self_loops == 0, f"{self_loops} self-loops", self_loops)
    id_set = set(ids)
    unk_src = int((~edges["source"].isin(id_set)).sum())
    unk_tgt = int((~edges["target"].isin(id_set)).sum())
    r.add("unknown_sources", unk_src == 0, f"{unk_src} edges with unknown source", unk_src)
    r.add("unknown_targets", unk_tgt == 0, f"{unk_tgt} edges with unknown target", unk_tgt)

    p = pd.to_numeric(edges["influence_probability"], errors="coerce")
    bad_p = int(((p < 0) | (p > 1) | ~np.isfinite(p)).sum())
    r.add("probability_in_unit_interval", bad_p == 0, f"{bad_p} probabilities outside [0, 1]", bad_p)
    if cfg is not None and bad_p == 0 and len(edges):
        lo, hi = cfg.probability.p_min, cfg.probability.p_max
        out = int(((p < lo - 1e-9) | (p > hi + 1e-9)).sum())
        r.add("probability_calibrated_range", out == 0, f"{out} probabilities outside the configured [{lo}, {hi}]", out, severity="warn")
        derived = influence_probability(edges, cfg.probability)
        mismatch = int((np.abs(derived - p.to_numpy()) > 10 ** -cfg.probability.decimals).sum())
        r.add("probability_derived_from_attributes", mismatch == 0, f"{mismatch} probabilities differ from the documented model", mismatch)
    if len(edges):
        q = p.quantile([0, 0.25, 0.5, 0.75, 1]).round(5).tolist()
        r.info("probability_distribution", f"min/q1/median/q3/max = {q}", q)

    e_problems = []
    if (edges["interaction_frequency"] <= 0).any():
        e_problems.append("interaction_frequency must be > 0")
    for col in ("interaction_count", "collaboration_count", "last_interaction"):
        if not _is_int_series(edges[col]) or (edges[col] < 0).any():
            e_problems.append(f"{col} must be non-negative integers")
    if not _is_int_series(edges["relationship_duration"]) or (edges["relationship_duration"] <= 0).any():
        e_problems.append("relationship_duration must be positive integers")
    for col in ("response_rate", "audience_overlap"):
        if ((edges[col] < 0) | (edges[col] > 1)).any():
            e_problems.append(f"{col} must be in [0, 1]")
    bad_types = sorted(set(edges["relationship_type"]) - set(RELATIONSHIP_TYPES))
    if bad_types:
        e_problems.append(f"unknown relationship_type {bad_types}")
    r.add("edge_numeric_validity", not e_problems, "; ".join(e_problems) or "all edge fields valid")

    # ── structure ─────────────────────────────────────────────────────────
    if len(edges):
        pair_set = set(zip(edges["source"], edges["target"]))
        recip = sum(1 for s, t in pair_set if (t, s) in pair_set)
        recip_share = recip / len(pair_set)
        r.add("reciprocal_relationships", recip > 0, f"{recip_share:.1%} of edges are reciprocated ({recip // 2} mutual pairs)", round(recip_share, 4), severity="warn")

        pos = {nid: i for i, nid in enumerate(ids)}
        s_idx = edges["source"].map(pos)
        t_idx = edges["target"].map(pos)
        low_to_high = float((s_idx < t_idx).mean())
        r.add(
            "no_id_order_artifact",
            0.1 <= low_to_high <= 0.9,
            f"{low_to_high:.1%} of edges run from a lower to a higher id (50% expected without an artefact)",
            round(low_to_high, 4),
        )

    if graph is not None and graph.number_of_edges():
        is_dag = nx.is_directed_acyclic_graph(graph)
        sev = "fail" if graph.number_of_nodes() >= 100 else "warn"
        r.add("not_artificial_dag", not is_dag, "graph contains directed cycles" if not is_dag else "graph is a DAG", is_dag, severity=sev)
        indeg = np.array([d for _, d in graph.in_degree()])
        outdeg = np.array([d for _, d in graph.out_degree()])
        r.info("in_degree", f"mean {indeg.mean():.2f}, max {indeg.max()}, distinct values {len(set(indeg.tolist()))}", {"mean": round(float(indeg.mean()), 3), "max": int(indeg.max())})
        r.info("out_degree", f"mean {outdeg.mean():.2f}, max {outdeg.max()}, zero {int((outdeg == 0).sum())}", {"mean": round(float(outdeg.mean()), 3), "max": int(outdeg.max())})
        const_in = float((indeg == np.bincount(indeg).argmax()).mean())
        r.add("in_degree_not_constant", const_in <= 0.5, f"most common in-degree covers {const_in:.1%} of nodes", round(const_in, 4), severity="warn")
        wcc = nx.number_weakly_connected_components(graph)
        scc = nx.number_strongly_connected_components(graph)
        r.info("weakly_connected_components", f"{wcc} weakly connected components", wcc)
        r.info("strongly_connected_components", f"{scc} strongly connected components", scc)
        r.info("density", f"density {nx.density(graph):.6f}", round(nx.density(graph), 8))
        isolated = nx.number_of_isolates(graph)
        r.info("isolated_nodes", f"{isolated} isolated creators kept in the graph", isolated)
    return r
