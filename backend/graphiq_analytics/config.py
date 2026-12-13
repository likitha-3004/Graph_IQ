"""
Configuration for GraphIQ graph analytics.

Edge semantics (from the Phase 1 schema): a stored edge u -> v means "v
follows / engages with u", so influence flows u -> v and the edge weight
p(u,v) is the activation probability (the engine's p_eff).

Consequences used throughout:
  * PageRank is computed on the REVERSED graph (v -> u, the endorsement
    direction: a follower passes rank to whoever it follows), so rank
    accumulates on creators whose followers are themselves followed.
  * Shortest paths follow the stored direction (the route influence takes).
  * Weighted path length uses distance d(u,v) = -ln p(u,v): the most probable
    influence path (max product of p) is then the shortest path (min sum of d).
    Probabilities are never used directly as distances.
  * Closeness is OUT-closeness (distance from a creator to the creators it
    can reach), with the Wasserman-Faust correction for unreachable nodes.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Dict, Optional

# Metrics that may appear in an influence-score weighting (normalised inputs).
SCORABLE_METRICS = (
    "pagerank",
    "betweenness",            # weighted (-ln p distance)
    "betweenness_unweighted",  # hop count
    "closeness",              # out-closeness, hops
    "closeness_weighted",     # out-closeness, -ln p distance
    "out_degree",
    "in_degree",
    "total_degree",
    "out_strength",           # sum of p over out-edges
    "in_strength",
)

DEFAULT_SCORE_WEIGHTS = {"pagerank": 0.5, "betweenness": 0.3, "out_degree": 0.2}


def validate_weights(weights: Dict[str, float]) -> Dict[str, float]:
    """Weights must name scorable metrics, be finite and >= 0, and sum to 1."""
    if not weights:
        raise ValueError("score weights are empty")
    unknown = [k for k in weights if k not in SCORABLE_METRICS]
    if unknown:
        raise ValueError(f"unknown score metrics {unknown}; choose from {list(SCORABLE_METRICS)}")
    clean = {}
    for k, v in weights.items():
        v = float(v)
        if not (v == v) or v < 0 or v == float("inf"):
            raise ValueError(f"weight for {k} must be a finite number >= 0")
        clean[k] = v
    total = sum(clean.values())
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"score weights must sum to 1 (got {total:.6f})")
    return clean


def parse_weights(spec: Optional[str]) -> Optional[Dict[str, float]]:
    """'pagerank:0.4,betweenness:0.3,out_strength:0.3' -> dict (validated)."""
    if spec is None or not spec.strip():
        return None
    out = {}
    for part in spec.split(","):
        if ":" not in part:
            raise ValueError(f"bad weight '{part}', expected metric:value")
        k, v = part.split(":", 1)
        out[k.strip()] = float(v)
    return validate_weights(out)


@dataclass(frozen=True)
class AnalyticsConfig:
    pagerank_alpha: float = 0.85
    pagerank_tol: float = 1e-10
    pagerank_max_iter: int = 500
    betweenness_k: Optional[int] = 200  # sampled sources; None or >= n means exact
    betweenness_seed: int = 42
    louvain_seed: int = 42
    louvain_resolution: float = 1.0
    louvain_weighted: bool = True  # undirected weight = p(u,v) + p(v,u)
    distance_epsilon: float = 1e-12  # distance for p = 1 edges (-ln 1 = 0)
    score_weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SCORE_WEIGHTS))

    def __post_init__(self):
        if not 0 < self.pagerank_alpha < 1:
            raise ValueError("pagerank_alpha must be in (0, 1)")
        if self.louvain_resolution <= 0:
            raise ValueError("louvain_resolution must be > 0")
        validate_weights(self.score_weights)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def config_hash(self) -> str:
        blob = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode()).hexdigest()[:16]
