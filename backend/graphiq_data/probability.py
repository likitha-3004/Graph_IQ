"""
Influence probability model.

The probability that a source u activates a target v in one Independent
Cascade step is derived ONLY from the observable interaction attributes of
the edge (u, v). It is never sampled independently.

Normalised features, each in [0, 1]:

    f_freq   = log(1 + interaction_frequency) / log(1 + frequency_cap)   (capped at 1)
    f_resp   = response_rate
    f_collab = 1 - exp(-collaboration_count / collaboration_scale)
    f_dur    = min(relationship_duration / duration_cap_days, 1)
    f_rec    = exp(-last_interaction / recency_tau_days)

Linear score and bounded transform:

    z      = intercept + w_freq*f_freq + w_resp*f_resp + w_collab*f_collab
                       + w_dur*f_dur + w_rec*f_rec
    p(u,v) = p_min + (p_max - p_min) * sigmoid(z)

Because sigmoid(z) is in (0, 1), p is always in (p_min, p_max), which is a
sub-interval of [0, 1]. p is strictly increasing in every feature (all
weights are positive) and is a pure function of the edge's attributes and
the config, so the same input always gives the same probability.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ProbabilityConfig

FEATURE_COLUMNS = (
    "interaction_frequency",
    "response_rate",
    "collaboration_count",
    "relationship_duration",
    "last_interaction",
)


def edge_features(edges: pd.DataFrame, cfg: ProbabilityConfig) -> pd.DataFrame:
    """Return the five normalised features for each edge (columns f_*)."""
    freq = edges["interaction_frequency"].to_numpy(dtype=float)
    resp = edges["response_rate"].to_numpy(dtype=float)
    collab = edges["collaboration_count"].to_numpy(dtype=float)
    dur = edges["relationship_duration"].to_numpy(dtype=float)
    last = edges["last_interaction"].to_numpy(dtype=float)

    f_freq = np.minimum(np.log1p(np.maximum(freq, 0.0)) / np.log1p(cfg.frequency_cap), 1.0)
    f_resp = np.clip(resp, 0.0, 1.0)
    f_collab = 1.0 - np.exp(-np.maximum(collab, 0.0) / cfg.collaboration_scale)
    f_dur = np.clip(dur / cfg.duration_cap_days, 0.0, 1.0)
    f_rec = np.exp(-np.maximum(last, 0.0) / cfg.recency_tau_days)
    return pd.DataFrame(
        {
            "f_frequency": f_freq,
            "f_response_rate": f_resp,
            "f_collaboration": f_collab,
            "f_duration": f_dur,
            "f_recency": f_rec,
        },
        index=edges.index,
    )


def influence_probability(edges: pd.DataFrame, cfg: ProbabilityConfig) -> np.ndarray:
    """Vectorised p(u,v) for every row of ``edges`` (rounded to cfg.decimals)."""
    f = edge_features(edges, cfg)
    z = (
        cfg.intercept
        + cfg.w_frequency * f["f_frequency"].to_numpy()
        + cfg.w_response_rate * f["f_response_rate"].to_numpy()
        + cfg.w_collaboration * f["f_collaboration"].to_numpy()
        + cfg.w_duration * f["f_duration"].to_numpy()
        + cfg.w_recency * f["f_recency"].to_numpy()
    )
    s = 1.0 / (1.0 + np.exp(-z))
    p = cfg.p_min + (cfg.p_max - cfg.p_min) * s
    return np.round(p, cfg.decimals)


def probability_bounds(cfg: ProbabilityConfig) -> tuple[float, float]:
    """The interval every derived probability must fall in."""
    return cfg.p_min, cfg.p_max
