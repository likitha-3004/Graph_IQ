"""Monte Carlo IC evaluation, marginal gain and engine information (unified engine)."""
from __future__ import annotations

from typing import List

from graphiq_engine import UnknownSeedError
from models.responses import EngineInfoResponse, MarginalGainResponse, MonteCarloResponse
from state import AppState

from .errors import InvalidInput


def _known(state: AppState, ids: List[str]) -> None:
    unknown = [i for i in dict.fromkeys(ids) if i not in state.engine.cg.index]
    if unknown:
        raise InvalidInput(f"Unknown influencer ids: {unknown[:20]}")


def monte_carlo(state: AppState, seed_ids: List[str], simulations: int, random_seed: int,
                use_cache: bool = True) -> MonteCarloResponse:
    _known(state, seed_ids)
    try:
        res = state.engine.expected_spread(seed_ids, simulations, random_seed, use_cache=use_cache)
    except UnknownSeedError as exc:  # pragma: no cover - checked above
        raise InvalidInput(str(exc)) from exc
    d = res.to_dict()
    G = state.bundle.graph
    return MonteCarloResponse(
        seed_ids=d["seed_ids"], expected_spread=d["expected_spread"],
        standard_deviation=d["standard_deviation"], standard_error=d["standard_error"],
        confidence_interval=d["confidence_interval"], confidence_level=d["confidence_level"],
        trial_percentile_interval=d["trial_percentile_interval"], min_spread=d["min_spread"],
        max_spread=d["max_spread"], activated_node_count=d["activated_node_count"],
        spread_percentage=d["spread_percentage"], eligible_node_count=d["eligible_node_count"],
        simulation_count=d["simulation_count"], random_seed=d["random_seed"], dataset_hash=d["dataset_hash"],
        probability_model=d["probability_model"], method=d["method"], cached=d["cached"],
        cascade_distribution=d["cascade_distribution"],
        seed_followers_total=sum(int(G.nodes[s].get("followers", 0)) for s in d["seed_ids"]),
    )


def marginal_gain(state: AppState, seed_ids: List[str], candidate: str, simulations: int,
                  random_seed: int, use_cache: bool = True) -> MarginalGainResponse:
    _known(state, list(seed_ids) + [candidate])
    base = state.engine.expected_spread(seed_ids, simulations, random_seed, use_cache=use_cache)
    with_v = state.engine.expected_spread(list(seed_ids) + [candidate], simulations, random_seed, use_cache=use_cache)
    return MarginalGainResponse(
        seed_ids=base.seed_ids, candidate_id=candidate, spread_without=round(base.expected_spread, 4),
        spread_with=round(with_v.expected_spread, 4),
        marginal_gain=round(with_v.expected_spread - base.expected_spread, 4),
        simulation_count=simulations, random_seed=random_seed, dataset_hash=state.engine.dataset_hash,
        probability_model=state.engine.probability_model_info())


def engine_info(state: AppState) -> EngineInfoResponse:
    s = state.settings
    e = state.engine
    return EngineInfoResponse(
        **e.info(),
        optimizer_worlds={"simulation_count": s.spread_opt_simulations, "random_seed": s.spread_opt_seed},
        evaluation_worlds={"simulation_count": s.spread_eval_simulations, "random_seed": s.spread_eval_seed},
        cache=e.cache.stats() if e.cache else {"enabled": False},
    )
