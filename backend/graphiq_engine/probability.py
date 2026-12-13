"""
The one place where an edge's effective activation probability is defined.

    p_eff(u, v) = clip( p(u,v) * overlap_factor(u,v), 0, 1 )

p(u,v)
    The edge's ``influence_probability`` from the Phase 1 dataset. It is
    already derived from the interaction attributes (frequency, response rate,
    collaborations, duration, recency) and lies in [0.01, 0.10].

overlap_factor(u,v)
    Default model "none": factor = 1.

    Why no audience-overlap discount by default: portfolio-level redundancy
    is already handled by the Independent Cascade model itself, because each
    node is counted at most once in sigma(S); a node already activated by one
    seed contributes nothing when another seed reaches it. The old code also
    multiplied every edge by (1 - 0.5*overlap), which discounts the same
    redundancy a second time. In addition, the schema-2 ``audience_overlap``
    column is synthetic and derived from industry/niche/platform similarity,
    which the edge-formation model already uses, so it carries no independent
    evidence about activation.

    An explicit, documented alternative is available for experiments:
    "linear": factor = 1 - overlap_strength * audience_overlap, with
    overlap_strength in [0, 1]. It must be switched on deliberately and is
    part of the model hash, so cached results never mix the two models.

Missing attributes are handled explicitly: missing_policy="error" (default)
raises; "zero" treats the edge as unable to activate.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from typing import Mapping, Optional

ENGINE_VERSION = "ic-engine-1.0"


class MissingEdgeProbability(KeyError):
    pass


@dataclass(frozen=True)
class ProbabilityModel:
    probability_attr: str = "influence_probability"
    overlap_adjustment: str = "none"  # "none" | "linear"
    overlap_attr: str = "audience_overlap"
    overlap_strength: float = 0.0  # used only by "linear"
    missing_policy: str = "error"  # "error" | "zero"

    def __post_init__(self):
        if self.overlap_adjustment not in ("none", "linear"):
            raise ValueError(f"unknown overlap_adjustment {self.overlap_adjustment!r}")
        if self.missing_policy not in ("error", "zero"):
            raise ValueError(f"unknown missing_policy {self.missing_policy!r}")
        if not 0.0 <= self.overlap_strength <= 1.0:
            raise ValueError("overlap_strength must be in [0, 1]")

    def to_dict(self) -> dict:
        return {"model": "independent_cascade", "engine_version": ENGINE_VERSION, **asdict(self)}

    @property
    def model_hash(self) -> str:
        blob = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


def p_eff(edge_attrs: Mapping, model: ProbabilityModel, u: Optional[str] = None, v: Optional[str] = None) -> float:
    """Effective activation probability of one directed edge (u -> v)."""
    raw = edge_attrs.get(model.probability_attr)
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        if model.missing_policy == "zero":
            return 0.0
        raise MissingEdgeProbability(f"edge {u}->{v} has no {model.probability_attr!r}")
    p = float(raw)
    if not math.isfinite(p) or p < 0.0 or p > 1.0:
        raise ValueError(f"edge {u}->{v}: probability {p} outside [0, 1]")
    if model.overlap_adjustment == "linear":
        ov = edge_attrs.get(model.overlap_attr)
        if ov is None:
            if model.missing_policy == "zero":
                return 0.0
            raise MissingEdgeProbability(f"edge {u}->{v} has no {model.overlap_attr!r}")
        p *= 1.0 - model.overlap_strength * min(max(float(ov), 0.0), 1.0)
    return min(max(p, 0.0), 1.0)
