"""
Configuration for the GraphIQ synthetic dataset pipeline.

Every number that shapes the generated data lives here, so a dataset can be
reproduced exactly from (SCHEMA_VERSION, GenerationConfig). The config is
stored in ``dataset_metadata.json`` and is part of the dataset fingerprint.

All values are MODELLING ASSUMPTIONS for a synthetic dataset. They are not
measurements of real B2B creators.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Dict, List

# Bump when the CSV schema or the meaning of a column changes.
SCHEMA_VERSION = "2.0.0"

# ── Taxonomies ──────────────────────────────────────────────────────────────
# industry -> niches. Niches are always B2B topics, never platform names.
B2B_TAXONOMY: Dict[str, List[str]] = {
    "SaaS & Cloud Computing": [
        "SaaS Growth",
        "Cloud Infrastructure",
        "DevOps & Platform Engineering",
    ],
    "FinTech": ["Payments", "Digital Lending", "WealthTech"],
    "Artificial Intelligence & Data": [
        "Machine Learning",
        "Data Engineering",
        "Generative AI",
    ],
    "Cybersecurity": ["Application Security", "Cloud Security", "Identity & Access"],
    "Digital Marketing & MarTech": [
        "B2B Content Marketing",
        "Marketing Automation",
        "Demand Generation",
    ],
    "HR Tech & Future of Work": ["Talent Acquisition", "People Analytics"],
    "Supply Chain & Logistics Tech": ["Supply Chain Analytics", "Logistics Automation"],
}

PLATFORMS: List[str] = ["LinkedIn", "X (Twitter)", "YouTube", "Newsletter", "Podcast"]

RELATIONSHIP_TYPES: List[str] = [
    "Strategic Partnership",
    "Content Collaboration",
    "Peer Referral",
    "Audience Engagement",
]


# ── Sub-configs ─────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class NodeConfig:
    """Distributions for creator (node) attributes."""

    industry_weights: Dict[str, float] = field(
        default_factory=lambda: {
            "SaaS & Cloud Computing": 0.20,
            "FinTech": 0.15,
            "Artificial Intelligence & Data": 0.18,
            "Cybersecurity": 0.14,
            "Digital Marketing & MarTech": 0.15,
            "HR Tech & Future of Work": 0.09,
            "Supply Chain & Logistics Tech": 0.09,
        }
    )
    platform_weights: Dict[str, float] = field(
        default_factory=lambda: {
            "LinkedIn": 0.45,
            "X (Twitter)": 0.20,
            "YouTube": 0.12,
            "Newsletter": 0.13,
            "Podcast": 0.10,
        }
    )
    # followers ~ LogNormal(mu, sigma) * platform scale, clipped
    followers_log_mu: float = 8.3
    followers_log_sigma: float = 1.25
    followers_min: int = 50
    followers_max: int = 2_000_000
    platform_follower_scale: Dict[str, float] = field(
        default_factory=lambda: {
            "LinkedIn": 1.0,
            "X (Twitter)": 1.1,
            "YouTube": 1.3,
            "Newsletter": 0.6,
            "Podcast": 0.5,
        }
    )
    # engagement = base[platform] * (followers / followers_ref) ** elasticity * LogNormal(0, sigma)
    engagement_base: Dict[str, float] = field(
        default_factory=lambda: {
            "LinkedIn": 0.035,
            "X (Twitter)": 0.015,
            "YouTube": 0.040,
            "Newsletter": 0.060,
            "Podcast": 0.050,
        }
    )
    engagement_followers_ref: float = 4000.0
    engagement_elasticity: float = -0.15  # larger audiences engage less, per follower
    engagement_noise_sigma: float = 0.35
    engagement_min: float = 0.002
    engagement_max: float = 0.25
    # account status and growth
    inactive_share: float = 0.045
    growth_active_mean: float = 8.0
    growth_active_sd: float = 10.0
    growth_inactive_mean: float = -6.0
    growth_inactive_sd: float = 5.0
    # posting
    years_active_min: int = 1
    years_active_max: int = 15
    posts_per_week_log_mu: float = 0.2
    posts_per_week_log_sigma: float = 0.6
    inactive_posting_factor: float = 0.4
    # activity_reach = followers * clip(reach_base + reach_engagement_mult * engagement, max) * activity factor
    reach_base: float = 0.08
    reach_engagement_mult: float = 3.0
    reach_ratio_max: float = 0.9
    inactive_reach_factor: float = 0.1


@dataclass(frozen=True)
class EdgeConfig:
    """
    Attention model for directed edges.

    Edge u -> v means: v follows / engages with u's content, so u's posts can
    reach and influence v. Influence (and Independent Cascade activation)
    travels along the edge direction, from source to target.
    """

    mean_sources_followed: float = 3.6  # Poisson mean of sources each node follows
    inactive_follow_factor: float = 0.3  # inactive accounts follow fewer sources
    popularity_exponent: float = 0.9  # source attractiveness ~ followers ** exponent
    inactive_source_factor: float = 0.25  # inactive sources attract fewer new followers
    homophily_same_industry: float = 4.0
    homophily_same_niche: float = 1.5  # applied on top of same-industry
    homophily_same_platform: float = 1.3
    # reciprocity: P(add v->u | u->v) = base + industry bonus + peer bonus * similarity
    reciprocity_base: float = 0.05
    reciprocity_same_industry: float = 0.05
    reciprocity_peer: float = 0.12
    reciprocity_max: float = 0.6
    # latent tie strength t in (0,1) drives all interaction attributes of an edge
    tie_intercept: float = -1.6
    tie_same_industry: float = 1.0
    tie_same_niche: float = 0.6
    tie_reciprocal: float = 0.9
    tie_both_active: float = 0.6
    tie_noise_sd: float = 0.8
    # interaction attribute ranges
    duration_min_days: int = 30
    duration_max_days: int = 1460
    frequency_min: float = 0.05  # interactions per week
    frequency_max: float = 20.0
    last_interaction_max_days: int = 365
    collaboration_base_rate: float = 0.1  # collaborations ~ Poisson(base + per_year * t^2 * years)
    collaboration_per_year: float = 2.0
    strategic_min_collaborations: int = 5
    strategic_min_tie: float = 0.6


@dataclass(frozen=True)
class ProbabilityConfig:
    """
    Influence probability model (see graphiq_data/probability.py).

    p(u,v) = p_min + (p_max - p_min) * sigmoid(intercept + sum_i w_i * f_i(u,v))

    The calibration range [p_min, p_max] = [0.01, 0.10] is an empirical
    modelling assumption; validation reports the resulting cascade sizes.
    """

    p_min: float = 0.01
    p_max: float = 0.10
    intercept: float = -3.0
    w_frequency: float = 2.0
    w_response_rate: float = 1.5
    w_collaboration: float = 1.0
    w_duration: float = 0.5
    w_recency: float = 1.5
    frequency_cap: float = 20.0  # interactions/week mapped to feature 1.0 (log scale)
    collaboration_scale: float = 3.0  # f = 1 - exp(-collaborations / scale)
    duration_cap_days: float = 1095.0
    recency_tau_days: float = 30.0  # f = exp(-last_interaction / tau)
    decimals: int = 6


@dataclass(frozen=True)
class CostConfig:
    """
    Creator cost model (see graphiq_data/cost.py), in INR.

    cost = base_rate[platform] * (followers/1000) ** followers_exponent
                               * (engagement/engagement_ref) ** engagement_exponent
                               * industry_multiplier[industry] * LogNormal(0, noise_sigma)
    then clipped below at min_cost (a safety floor that should bind rarely).
    """

    base_rate: Dict[str, float] = field(
        default_factory=lambda: {
            "LinkedIn": 1800.0,
            "X (Twitter)": 1000.0,
            "YouTube": 2200.0,
            "Newsletter": 2500.0,
            "Podcast": 2000.0,
        }
    )
    followers_exponent: float = 0.75
    engagement_ref: float = 0.03
    engagement_exponent: float = 0.5
    industry_multiplier: Dict[str, float] = field(
        default_factory=lambda: {
            "SaaS & Cloud Computing": 1.10,
            "FinTech": 1.20,
            "Artificial Intelligence & Data": 1.25,
            "Cybersecurity": 1.30,
            "Digital Marketing & MarTech": 1.00,
            "HR Tech & Future of Work": 0.90,
            "Supply Chain & Logistics Tech": 0.95,
        }
    )
    noise_sigma: float = 0.25
    min_cost: float = 500.0
    max_share_at_min: float = 0.05  # validation: at most 5% of nodes may sit on the floor


@dataclass(frozen=True)
class GenerationConfig:
    seed: int = 42
    n_nodes: int = 4500
    nodes: NodeConfig = field(default_factory=NodeConfig)
    edges: EdgeConfig = field(default_factory=EdgeConfig)
    probability: ProbabilityConfig = field(default_factory=ProbabilityConfig)
    cost: CostConfig = field(default_factory=CostConfig)

    # ── serialisation ──────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        """Canonical JSON (sorted keys) used in the fingerprint."""
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_dict(cls, d: dict) -> "GenerationConfig":
        d = dict(d or {})
        return cls(
            seed=int(d.get("seed", 42)),
            n_nodes=int(d.get("n_nodes", 4500)),
            nodes=NodeConfig(**d.get("nodes", {})),
            edges=EdgeConfig(**d.get("edges", {})),
            probability=ProbabilityConfig(**d.get("probability", {})),
            cost=CostConfig(**d.get("cost", {})),
        )

    def replace(self, **kwargs) -> "GenerationConfig":
        d = self.to_dict()
        d.update(kwargs)
        return GenerationConfig.from_dict(d)
