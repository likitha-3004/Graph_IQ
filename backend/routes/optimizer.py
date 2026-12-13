from fastapi import APIRouter, Depends, status

from models.requests import CampaignRequest, CompareRequest
from models.responses import CompareResponse, JobCreatedResponse, JobListResponse, JobStatusResponse, OptimizationResponse
from services import optimization_service as opt
from state import AppState, get_state, graph_state

from .deps import AUTHED, R404, R422, current_username

router = APIRouter(prefix="/api/v1", tags=["Optimize"])
DOC = {**AUTHED, **R422}


@router.post("/optimize", response_model=OptimizationResponse, responses=DOC)
def blii(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """BLII: cost-benefit greedy on unified IC marginal gains with exact local updates (heuristic)."""
    with opt.slot(state):
        return opt.run(state, "blii", body)


@router.post("/optimize/greedy", response_model=OptimizationResponse, responses=DOC)
def greedy(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Plain budgeted greedy, best of cost-benefit / unit-cost / best singleton: (1/2)(1-1/e)."""
    with opt.slot(state):
        return opt.run(state, "greedy", body)


@router.post("/optimize/celf", response_model=OptimizationResponse, responses=DOC)
def celf(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """CELF lazy-forward greedy (same portfolio as plain greedy, fewer evaluations)."""
    with opt.slot(state):
        return opt.run(state, "celf", body)


@router.post("/optimize/celf-plus-plus", response_model=OptimizationResponse, responses=DOC)
def celf_pp(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """CELF++ with the previous-best marginal-gain cache."""
    with opt.slot(state):
        return opt.run(state, "celf_pp", body)


@router.post("/optimize/community", response_model=OptimizationResponse, responses=DOC)
def community(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Community-aware: feasible proportional allocation over Louvain communities, CELF per community."""
    with opt.slot(state):
        return opt.run(state, "community", body)


@router.post("/optimize/prefilter-celf", response_model=OptimizationResponse, responses=DOC)
def prefilter_celf(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Heuristic pre-filter + CELF (documented feature weights; not a trained model)."""
    with opt.slot(state):
        return opt.run(state, "prefilter_celf", body)


@router.post("/optimize/growth-recency", response_model=OptimizationResponse, responses=DOC)
def growth_recency(body: CampaignRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Growth and Recency Heuristic (no temporal model; no prediction)."""
    with opt.slot(state):
        return opt.run(state, "growth_recency", body)


@router.post("/optimize/graphsage-celf", response_model=OptimizationResponse, responses=DOC, deprecated=True)
def graphsage_celf_deprecated(body: CampaignRequest, _u: str = Depends(current_username),
                              state: AppState = Depends(graph_state)):
    """Deprecated path: runs Heuristic Pre-filter + CELF."""
    with opt.slot(state):
        return opt.run(state, "prefilter_celf", body, deprecated_path="/api/v1/optimize/prefilter-celf")


@router.post("/optimize/temporal-gnn", response_model=OptimizationResponse, responses=DOC, deprecated=True)
def temporal_gnn_deprecated(body: CampaignRequest, _u: str = Depends(current_username),
                            state: AppState = Depends(graph_state)):
    """Deprecated path: runs the Growth and Recency Heuristic."""
    with opt.slot(state):
        return opt.run(state, "growth_recency", body, deprecated_path="/api/v1/optimize/growth-recency")


@router.post("/optimize/compare", response_model=CompareResponse, responses=DOC)
def compare(body: CompareRequest, _u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Every requested optimizer (default: all seven) under one methodology. Runs synchronously
    (about 11 s for all seven at INR 50,000); use /optimize/compare/jobs to run it in the background."""
    with opt.slot(state):
        return opt.compare(state, body)


@router.post("/optimize/compare/jobs", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED,
             responses=DOC)
def compare_job(body: CompareRequest, user: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Queue a comparison; poll /api/v1/jobs/{job_id}."""
    return state.jobs.submit_compare(user, body)


@router.get("/jobs", response_model=JobListResponse, tags=["Jobs"], responses=AUTHED)
def job_list(user: str = Depends(current_username), state: AppState = Depends(get_state)):
    """Your jobs, newest first, with execution metadata (never another user's)."""
    return state.jobs.list_for(user)


@router.post("/jobs/{job_id}/retry", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED,
             tags=["Jobs"], responses={**AUTHED, **R404, **R422})
def job_retry(job_id: str, user: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Re-run a failed or cancelled job with the same request. Idempotent: a second call returns the
    retry already started instead of queuing another."""
    return state.jobs.retry(user, job_id)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse, tags=["Jobs"], responses={**AUTHED, **R404})
def job_status(job_id: str, user: str = Depends(current_username), state: AppState = Depends(get_state)):
    """queued | running | completed (with result) | failed (with error) | cancelled. Visible from every worker."""
    return state.jobs.status(user, job_id)


@router.delete("/jobs/{job_id}", response_model=JobStatusResponse, tags=["Jobs"], responses={**AUTHED, **R404})
def job_cancel(job_id: str, user: str = Depends(current_username), state: AppState = Depends(get_state)):
    """Cancel: a queued job stops immediately; a running comparison stops before its next algorithm."""
    return state.jobs.cancel(user, job_id)
