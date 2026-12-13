"""Campaigns: per-user saved settings, portfolio and run history (Phase 10).

Every route requires a token and only ever touches the caller's own campaigns;
another user's campaign id returns 404.
"""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query, status

from models.requests import (
    CampaignCompareRequest,
    CampaignCreateRequest,
    CampaignOptimizeRequest,
    CampaignPortfolioRequest,
    CampaignSimulateRequest,
    CampaignUpdateRequest,
)
from models.responses import (
    CampaignDeletedResponse,
    CampaignDetail,
    CampaignListResponse,
    CampaignRunListResponse,
    CampaignRunResponse,
    JobCreatedResponse,
)
from services import campaign_service as svc
from state import AppState, get_state, graph_state

from .deps import AUTHED, R404, R422, current_username

router = APIRouter(prefix="/api/v1/campaigns", tags=["Campaigns"])
DOC = {**AUTHED, **R404, **R422}


@router.post("", response_model=CampaignDetail, status_code=status.HTTP_201_CREATED, responses={**AUTHED, **R422})
def create(body: CampaignCreateRequest, user: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Create a campaign. Filters, locked seeds and budget are validated like an optimisation request."""
    return svc.create(state, user, body)


@router.get("", response_model=CampaignListResponse, responses=AUTHED)
def list_campaigns(user: str = Depends(current_username), state: AppState = Depends(get_state)):
    """Your campaigns, most recently updated first."""
    return svc.list_for(state, user)


@router.get("/{campaign_id}", response_model=CampaignDetail, responses={**AUTHED, **R404})
def get_campaign(campaign_id: str, user: str = Depends(current_username), state: AppState = Depends(get_state)):
    return svc.get(state, user, campaign_id)


@router.patch("/{campaign_id}", response_model=CampaignDetail, responses=DOC)
def update(campaign_id: str, body: CampaignUpdateRequest, user: str = Depends(current_username),
           state: AppState = Depends(graph_state)):
    """Change any subset of name, description, budget and saved settings."""
    return svc.update(state, user, campaign_id, body)


@router.delete("/{campaign_id}", response_model=CampaignDeletedResponse, responses={**AUTHED, **R404})
def delete(campaign_id: str, user: str = Depends(current_username), state: AppState = Depends(get_state)):
    """Delete the campaign and its run history; its queued or running jobs are cancelled."""
    return svc.delete(state, user, campaign_id)


@router.post("/{campaign_id}/optimize", response_model=CampaignRunResponse, responses=DOC)
def optimize(campaign_id: str, body: CampaignOptimizeRequest, user: str = Depends(current_username),
             state: AppState = Depends(graph_state)):
    """Run one optimizer with the campaign's budget and settings; the result is saved and becomes the portfolio."""
    return svc.optimize(state, user, campaign_id, body)


@router.post("/{campaign_id}/simulate", response_model=CampaignRunResponse, responses=DOC)
def simulate(campaign_id: str, body: CampaignSimulateRequest, user: str = Depends(current_username),
             state: AppState = Depends(graph_state)):
    """Monte Carlo evaluation of the selected portfolio (or given seed_ids); the result is saved."""
    return svc.simulate(state, user, campaign_id, body)


@router.post("/{campaign_id}/relevance", response_model=CampaignRunResponse, responses=DOC)
def relevance(campaign_id: str, user: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Campaign relevance from the saved keywords, filters and description; the result is saved."""
    return svc.relevance(state, user, campaign_id)


@router.post("/{campaign_id}/compare/jobs", response_model=JobCreatedResponse,
             status_code=status.HTTP_202_ACCEPTED, responses=DOC)
def compare_job(campaign_id: str, body: CampaignCompareRequest, user: str = Depends(current_username),
                state: AppState = Depends(graph_state)):
    """Queue a comparison with the campaign's settings; it is saved as a run when it finishes."""
    return svc.compare_job(state, user, campaign_id, body)


@router.put("/{campaign_id}/portfolio", response_model=CampaignDetail, responses=DOC)
def select_portfolio(campaign_id: str, body: CampaignPortfolioRequest, user: str = Depends(current_username),
                     state: AppState = Depends(graph_state)):
    """Select the portfolio from an earlier optimisation run, or set explicit seed ids (within budget)."""
    return svc.select_portfolio(state, user, campaign_id, body)


@router.get("/{campaign_id}/runs", response_model=CampaignRunListResponse, responses={**AUTHED, **R404, **R422})
def list_runs(campaign_id: str,
              kind: Optional[Literal["optimization", "simulation", "comparison", "relevance"]] = Query(default=None),
              user: str = Depends(current_username), state: AppState = Depends(get_state)):
    """Optimisation, simulation, comparison and relevance history, newest first."""
    return svc.runs(state, user, campaign_id, kind)


@router.get("/{campaign_id}/runs/{run_id}", response_model=CampaignRunResponse, responses={**AUTHED, **R404})
def run_detail(campaign_id: str, run_id: str, user: str = Depends(current_username),
               state: AppState = Depends(get_state)):
    """One run with its full stored result."""
    return svc.run_detail(state, user, campaign_id, run_id)
