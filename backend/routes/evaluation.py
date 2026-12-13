from fastapi import APIRouter, Depends

from models.requests import MarginalGainRequest, MonteCarloRequest
from models.responses import MarginalGainResponse, MonteCarloResponse
from services import propagation_service
from state import AppState, graph_state

from .deps import AUTHED, R422, current_username

router = APIRouter(prefix="/api/v1/evaluate", tags=["Evaluation"])


@router.post("/monte-carlo", response_model=MonteCarloResponse, responses={**AUTHED, **R422})
def monte_carlo(body: MonteCarloRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Seed-set evaluation and spread statistics: sigma(S) under Independent Cascade
    (10-500 simulations, explicit random seed, 95% confidence interval of the mean).
    Unknown influencer ids return 422."""
    return propagation_service.monte_carlo(state, body.seed_ids, body.num_simulations, body.random_seed,
                                           use_cache=body.use_cache)


@router.post("/marginal-gain", response_model=MarginalGainResponse, responses={**AUTHED, **R422})
def marginal_gain(body: MarginalGainRequest, _u: str = Depends(current_username),
                  state: AppState = Depends(graph_state)):
    """Delta(v | S) = sigma(S + v) - sigma(S) on common simulated worlds (never negative)."""
    return propagation_service.marginal_gain(state, body.seed_ids, body.candidate_id, body.num_simulations,
                                             body.random_seed, use_cache=body.use_cache)
