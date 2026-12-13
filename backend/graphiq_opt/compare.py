"""
Common comparison service: every algorithm gets the same dataset, graph,
budget, eligibility filters, propagation model, probability configuration,
optimizer worlds, and is evaluated on the same independent evaluation worlds.
"""
from __future__ import annotations

import time
from typing import Dict, Iterable, Optional

from .algorithms import OPTIMIZERS
from .context import Filters, OptContext
from .result import OptimizationResult


def evaluate(ctx: OptContext, result: OptimizationResult) -> dict:
    """Serialise a result with its independent IC evaluation (eval worlds)."""
    ev = ctx.engine.expected_spread(result.seeds, ctx.eval_simulations, ctx.eval_seed)
    d = ev.to_dict()
    total_cost = result.total_cost
    G = ctx.G
    return {
        "algorithm": result.name,
        "key": result.key,
        "implementation_type": result.implementation_type,
        "classification": result.classification,
        "approximation_guarantee": result.guarantee,
        "selected_influencers": result.seeds,
        "seeds_selected_count": len(result.seeds),
        "total_cost": round(total_cost, 2),
        "total_spent": round(total_cost, 2),
        "budget_allocated": result.budget,
        "remaining_budget": round(result.remaining_budget, 2),
        "expected_spread": d["expected_spread"],
        "spread_percentage": d["spread_percentage"],
        "cost_per_activated_node": round(total_cost / d["expected_spread"], 4) if d["expected_spread"] > 0 else None,
        "optimizer_world_spread": round(result.optimizer_spread, 6),
        "execution_time_s": round(result.runtime_s, 4),
        "gain_evaluations": result.gain_evaluations,
        "spread": d,
        "marginal_gain_history": [round(r.marginal_gain, 6) for r in result.audit],
        "optimized_seed_roster": [r.to_dict(G.nodes[r.influencer_id]) for r in result.audit],
        "details": result.details,
        # Sum of seed follower counts: audiences overlap and nothing propagates,
        # so this is NOT influence spread. Reported only for context.
        "seed_followers_total": sum(int(G.nodes[s].get("followers", 0)) for s in result.seeds),
    }


def run_one(ctx: OptContext, key: str, budget: float, filters: Filters, options: Optional[dict] = None) -> dict:
    fn = OPTIMIZERS[key]
    opts = dict(options or {})
    t = time.perf_counter()
    res = fn(ctx, budget, filters, **opts)
    res.runtime_s = time.perf_counter() - t
    return evaluate(ctx, res)


def compare(ctx: OptContext, budget: float, filters: Filters, algorithms: Optional[Iterable[str]] = None,
            options: Optional[Dict[str, dict]] = None) -> dict:
    keys = list(algorithms) if algorithms else list(OPTIMIZERS)
    unknown = [k for k in keys if k not in OPTIMIZERS]
    if unknown:
        raise KeyError(f"unknown algorithms: {unknown}")
    options = options or {}
    results = {k: run_one(ctx, k, budget, filters, options.get(k)) for k in keys}
    ranking = sorted(results, key=lambda k: (-results[k]["expected_spread"], results[k]["total_cost"], k))
    return {
        "budget_allocated": budget,
        "filters": {"niche": filters.niche, "industry": filters.industry},
        "ranking_by_expected_spread": ranking,
        "methodology": {
            "objective": "sigma(S): expected distinct activated creators, seeds included (Independent Cascade)",
            "optimizer_worlds": {"simulation_count": ctx.opt_simulations, "random_seed": ctx.opt_seed},
            "evaluation_worlds": {"simulation_count": ctx.eval_simulations, "random_seed": ctx.eval_seed},
            "dataset_hash": ctx.engine.dataset_hash,
            "probability_model": ctx.engine.probability_model_info(),
            "eligible_node_count": ctx.engine.eligible_node_count,
        },
        "results": results,
    }
