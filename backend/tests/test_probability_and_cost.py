"""Probability derivation and cost model."""
import math

import numpy as np
import pandas as pd
import pytest

from graphiq_data.config import CostConfig, ProbabilityConfig
from graphiq_data.cost import creator_cost
from graphiq_data.probability import influence_probability

BASE_EDGE = {
    "interaction_frequency": 1.0,
    "response_rate": 0.5,
    "collaboration_count": 1,
    "relationship_duration": 365,
    "last_interaction": 14,
}


def _p(cfg=ProbabilityConfig(), **overrides):
    row = {**BASE_EDGE, **overrides}
    return float(influence_probability(pd.DataFrame([row]), cfg)[0])


def test_probability_hand_computed():
    cfg = ProbabilityConfig()
    f = [
        math.log1p(1.0) / math.log1p(cfg.frequency_cap),
        0.5,
        1 - math.exp(-1 / cfg.collaboration_scale),
        365 / cfg.duration_cap_days,
        math.exp(-14 / cfg.recency_tau_days),
    ]
    w = [cfg.w_frequency, cfg.w_response_rate, cfg.w_collaboration, cfg.w_duration, cfg.w_recency]
    z = cfg.intercept + sum(a * b for a, b in zip(w, f))
    expected = cfg.p_min + (cfg.p_max - cfg.p_min) / (1 + math.exp(-z))
    assert _p(cfg) == pytest.approx(round(expected, cfg.decimals), abs=1e-9)


@pytest.mark.parametrize("field,lo,hi", [
    ("interaction_frequency", 0.1, 10.0),
    ("response_rate", 0.1, 0.9),
    ("collaboration_count", 0, 10),
    ("relationship_duration", 30, 1000),
])
def test_probability_increases_with_tie_evidence(field, lo, hi):
    assert _p(**{field: hi}) > _p(**{field: lo})


def test_probability_decreases_with_staleness():
    assert _p(last_interaction=1) > _p(last_interaction=200)


def test_probability_bounds_extremes():
    cfg = ProbabilityConfig()
    strong = _p(cfg, interaction_frequency=1e6, response_rate=1.0, collaboration_count=10**6,
                relationship_duration=10**6, last_interaction=0)
    weak = _p(cfg, interaction_frequency=1e-9, response_rate=0.0, collaboration_count=0,
              relationship_duration=1, last_interaction=10**6)
    assert 0 <= cfg.p_min <= weak < strong <= cfg.p_max <= 1


def test_probability_deterministic_and_stored_values_match(full_bundle):
    e = full_bundle.edges
    cfg = full_bundle.config.probability
    a = influence_probability(e, cfg)
    b = influence_probability(e.copy(), cfg)
    assert np.array_equal(a, b)
    assert np.allclose(a, e["influence_probability"].to_numpy(), atol=10 ** -cfg.decimals)


def test_probability_tracks_interactions_not_noise(full_bundle):
    e = full_bundle.edges
    p = e["influence_probability"]
    assert p.corr(e["interaction_frequency"]) > 0.4
    assert p.corr(e["response_rate"]) > 0.4
    assert p.corr(e["last_interaction"]) < 0
    assert p.between(0.01, 0.10).all()


def _nodes(**over):
    base = {"platform": ["LinkedIn"], "industry": ["FinTech"], "followers": [5000], "engagement_rate": [0.03]}
    base.update({k: [v] for k, v in over.items()})
    return pd.DataFrame(base)


def test_cost_monotone_in_audience_and_engagement():
    cfg = CostConfig()
    one = np.ones(1)
    assert creator_cost(_nodes(followers=50_000), one, cfg)[0] > creator_cost(_nodes(followers=5_000), one, cfg)[0]
    assert creator_cost(_nodes(engagement_rate=0.08), one, cfg)[0] > creator_cost(_nodes(engagement_rate=0.01), one, cfg)[0]
    assert creator_cost(_nodes(industry="Cybersecurity"), one, cfg)[0] > creator_cost(_nodes(industry="HR Tech & Future of Work"), one, cfg)[0]


def test_cost_sublinear_in_followers():
    cfg = CostConfig()
    one = np.ones(1)
    c1 = creator_cost(_nodes(followers=10_000), one, cfg)[0]
    c10 = creator_cost(_nodes(followers=100_000), one, cfg)[0]
    assert c10 / c1 == pytest.approx(10 ** cfg.followers_exponent, rel=1e-3)


def test_cost_variation_on_full_dataset(full_bundle):
    c = full_bundle.nodes["cost_quote"]
    assert (c > 0).all()
    assert (c == c.min()).mean() <= 0.05  # floor binds rarely (was 83.7% at 5,000)
    assert c.std() / c.mean() > 0.5
    assert c.nunique() > 0.9 * len(c)
    assert np.corrcoef(np.log(full_bundle.nodes["followers"]), np.log(c))[0, 1] > 0.6
