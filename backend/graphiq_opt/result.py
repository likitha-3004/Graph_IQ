"""Optimization result and audit trail (consistent units, one row per seed)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass
class AuditRow:
    selection_order: int
    influencer_id: str
    cost: float
    remaining_budget_before: float
    remaining_budget_after: float
    expected_spread_before: float  # optimizer worlds, expected activated creators
    expected_spread_after: float
    marginal_gain: float  # = after - before
    selection_ratio: float  # marginal_gain / cost (activations per INR)
    community: int
    selection_reason: str

    def to_dict(self, node_attrs: Optional[dict] = None) -> dict:
        d = asdict(self)
        for k in ("cost", "remaining_budget_before", "remaining_budget_after"):
            d[k] = round(d[k], 2)
        for k in ("expected_spread_before", "expected_spread_after", "marginal_gain"):
            d[k] = round(d[k], 6)
        d["selection_ratio"] = round(d["selection_ratio"], 10)
        a = node_attrs or {}
        # legacy keys read by the current frontend (same values, old names)
        d.update({
            "node_id": self.influencer_id,
            "niche": a.get("niche"),
            "industry": a.get("industry"),
            "platform": a.get("platform"),
            "followers": a.get("followers"),
            "expected_influence": d["marginal_gain"],
            "marginal_efficiency": d["selection_ratio"],
            "remaining_budget": d["remaining_budget_after"],
        })
        return d


@dataclass
class OptimizationResult:
    key: str
    name: str
    implementation_type: str
    classification: str  # "approximation" | "heuristic"
    guarantee: str
    budget: float
    seeds: List[str]
    audit: List[AuditRow]
    optimizer_spread: float  # sigma_hat on optimizer worlds
    runtime_s: float = 0.0
    gain_evaluations: int = 0
    details: dict = field(default_factory=dict)

    @property
    def total_cost(self) -> float:
        return sum(r.cost for r in self.audit)

    @property
    def remaining_budget(self) -> float:
        return self.budget - self.total_cost
