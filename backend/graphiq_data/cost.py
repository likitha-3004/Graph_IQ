"""
Creator cost model (INR). ``cost_quote`` is the single authoritative selection
cost: optimizers must read it and must not rescale it.

    cost = base_rate[platform]
           * (followers / 1000) ** followers_exponent        (sub-linear in audience)
           * (engagement_rate / engagement_ref) ** engagement_exponent
           * industry_multiplier[industry]                    (niche demand premium)
           * noise                                            (LogNormal(0, noise_sigma), drawn once per creator)
    cost = max(cost, min_cost)                                (safety floor, should bind rarely)

The noise term is drawn by the generator from the seeded RNG and passed in,
so cost_quote is reproducible for a given seed and config.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import CostConfig


def creator_cost(nodes: pd.DataFrame, noise: np.ndarray, cfg: CostConfig) -> np.ndarray:
    base = nodes["platform"].map(cfg.base_rate).to_numpy(dtype=float)
    ind = nodes["industry"].map(cfg.industry_multiplier).to_numpy(dtype=float)
    if np.isnan(base).any() or np.isnan(ind).any():
        raise ValueError("cost model: platform or industry missing from CostConfig")
    followers = nodes["followers"].to_numpy(dtype=float)
    eng = nodes["engagement_rate"].to_numpy(dtype=float)
    cost = (
        base
        * (followers / 1000.0) ** cfg.followers_exponent
        * (eng / cfg.engagement_ref) ** cfg.engagement_exponent
        * ind
        * noise
    )
    return np.round(np.maximum(cost, cfg.min_cost), 2)
