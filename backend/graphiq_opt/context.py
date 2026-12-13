"""
Shared optimization context: eligibility, costs, communities and the
objective (the unified IC engine on fixed optimizer worlds).

Units used everywhere in graphiq_opt
  * spread / marginal gain: expected number of distinct activated creators
    (seeds included), estimated on the optimizer worlds;
  * cost / budget: INR, from cost_quote (never rescaled);
  * selection ratio: marginal gain per INR.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import networkx as nx
import numpy as np

from graphiq_engine import CoverageState, SpreadEngine


def louvain_partition(G: nx.DiGraph, seed: int = 42, resolution: float = 1.0) -> Dict[str, int]:
    """
    Deterministic Louvain partition, delegated to graphiq_analytics so the
    optimizers and the analytics endpoints use one implementation. The API
    passes the analytics store's partition directly; this helper is for
    standalone use (tests, scripts) and gives the same result for the same
    graph and configuration.
    """
    from graphiq_analytics import detect_communities, weighted_graph

    probs = {(u, v): float(d.get("influence_probability", 1.0)) for u, v, d in G.edges(data=True)}
    return detect_communities(weighted_graph(G, probs), seed=seed, resolution=resolution)["partition"]


def _norm(values: np.ndarray) -> np.ndarray:
    lo, hi = float(np.min(values)), float(np.max(values))
    return np.zeros_like(values, dtype=float) if hi - lo <= 0 else (values - lo) / (hi - lo)


@dataclass
class Filters:
    niche: Optional[str] = None
    industry: Optional[str] = None

    @staticmethod
    def _active(v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip().lower()
        return None if v in ("", "all", "all categories", "none", "all communities", "all niches") else v

    def matches(self, attrs: dict) -> bool:
        """Case-insensitive substring match: 'security' matches every *Security niche."""
        nf, inf = self._active(self.niche), self._active(self.industry)
        if nf and nf not in str(attrs.get("niche", "")).lower():
            return False
        if inf and inf not in str(attrs.get("industry", "")).lower():
            return False
        return True


@dataclass
class OptContext:
    engine: SpreadEngine
    G: nx.DiGraph
    partition: Dict[str, int]
    opt_simulations: int = 200
    opt_seed: int = 101
    eval_simulations: int = 1000
    eval_seed: int = 2026
    # Per-request constraints. The shared context keeps the defaults; a request
    # with constraints works on dataclasses.replace(ctx, ...), never mutates it.
    locked: Tuple[int, ...] = ()  # engine indices that every portfolio must contain, in this order
    active_only: bool = True  # inactive accounts are ineligible unless the request allows them
    _features: Optional[dict] = field(default=None, repr=False)

    # ── objective ──────────────────────────────────────────────────────────
    def new_state(self) -> CoverageState:
        return self.engine.coverage(self.opt_simulations, self.opt_seed)

    # ── eligibility ────────────────────────────────────────────────────────
    def cost(self, i: int) -> float:
        return self.G.nodes[self.engine.cg.ids[i]].get("cost_quote", float("nan"))

    @staticmethod
    def valid_cost(c) -> bool:
        try:
            c = float(c)
        except (TypeError, ValueError):
            return False
        return math.isfinite(c) and c > 0

    def eligible(self, filters: Filters, budget: float) -> List[int]:
        """Creators with a valid positive cost <= budget that pass the filters, are active
        (unless active_only is False) and are not already locked into the portfolio."""
        out = []
        ids = self.engine.cg.ids
        locked = set(self.locked)
        for i, nid in enumerate(ids):
            if i in locked:
                continue
            a = self.G.nodes[nid]
            if self.active_only and not a.get("account_active", False):
                continue
            c = a.get("cost_quote")
            if not self.valid_cost(c) or float(c) > budget:
                continue
            if not filters.matches(a):
                continue
            out.append(i)
        return out

    def community_of(self, i: int) -> int:
        return int(self.partition.get(self.engine.cg.ids[i], -1))

    # ── node features for the heuristic optimizers ─────────────────────────
    def features(self) -> dict:
        """
        Raw per-node features (index-aligned with engine.cg.ids), all derived
        from the validated graph and the engine's p_eff:
          one_hop_reach   sum of p_eff over out-edges (expected direct activations)
          influence_pr    PageRank on the reversed graph weighted by p_eff
                          (high when a node points at nodes that point onward)
          out_recency     mean exp(-last_interaction/30) over out-edges (0 if none)
          followers, engagement_rate, growth_percentage (negatives kept)
        """
        if self._features is None:
            cg, G = self.engine.cg, self.G
            n = cg.n
            one_hop = np.zeros(n)
            np.add.at(one_hop, cg.src, cg.prob)
            rec_sum, outdeg = np.zeros(n), np.zeros(n)
            last = np.array([G.edges[cg.ids[u], cg.ids[v]].get("last_interaction", np.nan)
                             for u, v in zip(cg.src.tolist(), cg.dst.tolist())], dtype=float)
            np.add.at(rec_sum, cg.src, np.exp(-np.nan_to_num(last, nan=1e9) / 30.0))
            np.add.at(outdeg, cg.src, 1.0)
            out_recency = np.divide(rec_sum, outdeg, out=np.zeros(n), where=outdeg > 0)
            R = nx.DiGraph()
            R.add_nodes_from(range(n))
            R.add_weighted_edges_from(zip(cg.dst.tolist(), cg.src.tolist(), cg.prob.tolist()))
            pr = nx.pagerank(R, weight="weight", max_iter=200, tol=1e-6)
            nodes = [G.nodes[i] for i in cg.ids]
            self._features = {
                "one_hop_reach": one_hop,
                "influence_pr": np.array([pr[i] for i in range(n)]),
                "out_recency": out_recency,
                "followers": np.array([a.get("followers", 0) for a in nodes], dtype=float),
                "engagement_rate": np.array([a.get("engagement_rate", 0.0) for a in nodes], dtype=float),
                "growth_percentage": np.array([a.get("growth_percentage", 0.0) for a in nodes], dtype=float),
            }
        return self._features

    @staticmethod
    def normalised(values: np.ndarray, idx: List[int]) -> np.ndarray:
        """Min-max normalisation over the eligible candidates only."""
        return _norm(np.asarray(values, dtype=float)[idx]) if idx else np.zeros(0)
