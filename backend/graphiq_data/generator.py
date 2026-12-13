"""
Deterministic generator for the synthetic GraphIQ B2B creator network.

THE DATA IS SYNTHETIC. Names are placeholders ("Synthetic Creator 0042"),
and every attribute is drawn from the distributions in config.py. Nothing
here describes a real person, company or relationship.

Edge semantics
--------------
A directed edge (source=u, target=v) means: creator v follows and engages
with creator u's content, so u's posts reach v and u can influence v.
Influence and Independent Cascade activation travel source -> target.

How edges are formed (attention model, no dependence on id order)
------------------------------------------------------------------
1. Each creator v follows k_v ~ Poisson(mean_sources_followed) other
   creators (fewer if v is inactive). k_v = 0 is allowed, so isolated
   creators can exist.
2. v picks its sources without replacement with probability proportional to
       followers_u ** popularity_exponent
       * homophily (same industry, same niche, same platform)
       * inactive_source_factor if u is inactive.
   Popular creators therefore gain many followers (high out-degree), the way
   attention concentrates in real networks, but direction comes from who
   follows whom, never from the ids.
3. For each edge u -> v, v -> u is added with a probability that grows with
   same-industry membership and with how similar the two audiences are in
   size (peers follow each other back; small accounts rarely get followed
   back by large ones).
4. A latent tie strength t(u,v) in (0, 1), driven by homophily, reciprocity
   and account activity, generates all interaction attributes of the edge
   (frequency, counts, response rate, duration, recency, collaborations), so
   those attributes are mutually consistent.
5. influence_probability is then DERIVED from the interaction attributes by
   graphiq_data.probability (never drawn at random).
"""
from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd

from .config import B2B_TAXONOMY, PLATFORMS, GenerationConfig
from .cost import creator_cost
from .probability import influence_probability
from .schema import EDGE_COLUMNS, NODE_COLUMNS


def _norm(weights: dict, keys: list) -> np.ndarray:
    w = np.array([float(weights[k]) for k in keys])
    return w / w.sum()


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def generate_nodes(cfg: GenerationConfig, rng: np.random.Generator) -> pd.DataFrame:
    nc = cfg.nodes
    n = cfg.n_nodes
    industries = list(B2B_TAXONOMY.keys())

    industry = rng.choice(industries, size=n, p=_norm(nc.industry_weights, industries))
    u_niche = rng.random(n)
    niche = np.array(
        [B2B_TAXONOMY[ind][int(u * len(B2B_TAXONOMY[ind]))] for ind, u in zip(industry, u_niche)]
    )
    platform = rng.choice(PLATFORMS, size=n, p=_norm(nc.platform_weights, PLATFORMS))

    scale = np.array([nc.platform_follower_scale[p] for p in platform])
    followers = np.exp(rng.normal(nc.followers_log_mu, nc.followers_log_sigma, n)) * scale
    followers = np.clip(np.round(followers), nc.followers_min, nc.followers_max).astype(np.int64)

    eng_base = np.array([nc.engagement_base[p] for p in platform])
    eng = (
        eng_base
        * (followers / nc.engagement_followers_ref) ** nc.engagement_elasticity
        * np.exp(rng.normal(0.0, nc.engagement_noise_sigma, n))
    )
    eng = np.round(np.clip(eng, nc.engagement_min, nc.engagement_max), 4)

    active = rng.random(n) >= nc.inactive_share
    g_act = rng.normal(nc.growth_active_mean, nc.growth_active_sd, n)
    g_ina = rng.normal(nc.growth_inactive_mean, nc.growth_inactive_sd, n)
    growth = np.round(np.where(active, g_act, g_ina), 2)  # negative values are kept

    years = rng.integers(nc.years_active_min, nc.years_active_max + 1, n).astype(np.int64)
    ppw = np.exp(rng.normal(nc.posts_per_week_log_mu, nc.posts_per_week_log_sigma, n))
    ppw = ppw * np.where(active, 1.0, nc.inactive_posting_factor)
    post_count = np.round(years * 52 * ppw).astype(np.int64)

    reach_ratio = np.clip(nc.reach_base + nc.reach_engagement_mult * eng, 0.0, nc.reach_ratio_max)
    activity_factor = np.minimum(ppw, 1.0) * np.where(active, 1.0, nc.inactive_reach_factor)
    activity_reach = np.round(followers * reach_ratio * activity_factor).astype(np.int64)

    cost_noise = np.exp(rng.normal(0.0, cfg.cost.noise_sigma, n))

    nodes = pd.DataFrame(
        {
            "influencer_id": [f"user_{i}" for i in range(n)],
            "influencer_name": [f"Synthetic Creator {i:04d}" for i in range(n)],
            "industry": industry,
            "niche": niche,
            "platform": platform,
            "followers": followers,
            "engagement_rate": eng,
            "growth_percentage": growth,
            "activity_reach": activity_reach,
            "post_count": post_count,
            "years_active": years,
            "account_active": active,
        }
    )
    nodes["cost_quote"] = creator_cost(nodes, cost_noise, cfg.cost)
    return nodes[list(NODE_COLUMNS)]


def generate_edges(
    nodes: pd.DataFrame, cfg: GenerationConfig, rng: np.random.Generator
) -> pd.DataFrame:
    ec = cfg.edges
    n = len(nodes)
    ids = nodes["influencer_id"].to_numpy()
    ind_codes, _ = pd.factorize(nodes["industry"])
    niche_codes, _ = pd.factorize(nodes["niche"])
    plat_codes, _ = pd.factorize(nodes["platform"])
    followers = nodes["followers"].to_numpy(dtype=float)
    active = nodes["account_active"].to_numpy(dtype=bool)

    # 1-2. who follows whom ---------------------------------------------------
    k = rng.poisson(ec.mean_sources_followed * np.where(active, 1.0, ec.inactive_follow_factor), n)
    attractiveness = followers ** ec.popularity_exponent * np.where(
        active, 1.0, ec.inactive_source_factor
    )
    src_list, tgt_list = [], []
    for v in range(n):
        kv = int(min(k[v], n - 1))
        if kv == 0:
            continue
        w = attractiveness.copy()
        w *= np.where(ind_codes == ind_codes[v], ec.homophily_same_industry, 1.0)
        w *= np.where(niche_codes == niche_codes[v], ec.homophily_same_niche, 1.0)
        w *= np.where(plat_codes == plat_codes[v], ec.homophily_same_platform, 1.0)
        w[v] = 0.0
        chosen = rng.choice(n, size=kv, replace=False, p=w / w.sum())
        src_list.extend(int(u) for u in chosen)
        tgt_list.extend([v] * kv)

    src = np.array(src_list, dtype=np.int64)
    tgt = np.array(tgt_list, dtype=np.int64)
    pairs = set(zip(src.tolist(), tgt.tolist()))

    # 3. reciprocity ------------------------------------------------------------
    log_f = np.log10(followers)
    sim = np.clip(1.0 - np.abs(log_f[src] - log_f[tgt]) / 2.0, 0.0, 1.0)
    r = (
        ec.reciprocity_base
        + ec.reciprocity_same_industry * (ind_codes[src] == ind_codes[tgt])
        + ec.reciprocity_peer * sim
    )
    r = np.minimum(r, ec.reciprocity_max)
    draws = rng.random(len(src))
    add_src, add_tgt = [], []
    for u, v, ri, d in zip(src.tolist(), tgt.tolist(), r.tolist(), draws.tolist()):
        if d < ri and (v, u) not in pairs:
            pairs.add((v, u))
            add_src.append(v)
            add_tgt.append(u)
    src = np.concatenate([src, np.array(add_src, dtype=np.int64)])
    tgt = np.concatenate([tgt, np.array(add_tgt, dtype=np.int64)])

    # stable output order (by source position, then target position)
    order = np.lexsort((tgt, src))
    src, tgt = src[order], tgt[order]
    m = len(src)
    reciprocal = np.array([(v, u) in pairs for u, v in zip(src.tolist(), tgt.tolist())])

    # 4. latent tie strength -> interaction attributes --------------------------
    same_ind = ind_codes[src] == ind_codes[tgt]
    same_niche = niche_codes[src] == niche_codes[tgt]
    same_plat = plat_codes[src] == plat_codes[tgt]
    both_active = active[src] & active[tgt]
    t = _sigmoid(
        ec.tie_intercept
        + ec.tie_same_industry * same_ind
        + ec.tie_same_niche * same_niche
        + ec.tie_reciprocal * reciprocal
        + ec.tie_both_active * both_active
        + rng.normal(0.0, ec.tie_noise_sd, m)
    )

    duration = ec.duration_min_days + (ec.duration_max_days - ec.duration_min_days) * rng.beta(
        1.0 + 2.0 * t, 3.0 - 2.0 * t
    )
    duration = np.round(duration).astype(np.int64)
    freq = np.exp(rng.normal(-1.2 + 2.2 * t, 0.5))
    freq = np.round(np.clip(freq, ec.frequency_min, ec.frequency_max), 3)
    interaction_count = np.maximum(1, rng.poisson(freq * duration / 7.0)).astype(np.int64)
    response_rate = np.round(rng.beta(1.0 + 6.0 * t, 1.0 + 6.0 * (1.0 - t)), 2)
    collab = np.minimum(
        60, rng.poisson(ec.collaboration_base_rate + ec.collaboration_per_year * t**2 * duration / 365.0)
    ).astype(np.int64)
    last_active = np.minimum(
        ec.last_interaction_max_days, rng.exponential(7.0 / (freq + 0.1))
    )
    last_inactive = rng.integers(60, ec.last_interaction_max_days + 1, m)
    last_interaction = np.round(np.where(both_active, last_active, last_inactive)).astype(np.int64)

    rel_type = np.where(
        (collab >= ec.strategic_min_collaborations) & (t >= ec.strategic_min_tie),
        "Strategic Partnership",
        np.where(
            collab >= 1,
            "Content Collaboration",
            np.where(reciprocal, "Peer Referral", "Audience Engagement"),
        ),
    )
    overlap = 0.05 + 0.20 * same_ind + 0.15 * same_niche + 0.05 * same_plat
    overlap = np.round(np.clip(overlap + rng.normal(0.0, 0.05, m), 0.0, 1.0), 2)

    edges = pd.DataFrame(
        {
            "source": ids[src],
            "target": ids[tgt],
            "interaction_frequency": freq,
            "interaction_count": interaction_count,
            "collaboration_count": collab,
            "response_rate": response_rate,
            "relationship_duration": duration,
            "relationship_type": rel_type,
            "last_interaction": last_interaction,
            "audience_overlap": overlap,
        }
    )
    # 5. derived probability ------------------------------------------------------
    edges["influence_probability"] = influence_probability(edges, cfg.probability)
    return edges[list(EDGE_COLUMNS)]


def generate_dataset(cfg: GenerationConfig | None = None) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generate (nodes, edges). Same config -> identical frames."""
    cfg = cfg or GenerationConfig()
    rng = np.random.default_rng(cfg.seed)
    nodes = generate_nodes(cfg, rng)
    edges = generate_edges(nodes, cfg, rng)
    return nodes, edges
