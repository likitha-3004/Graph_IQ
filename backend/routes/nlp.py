from fastapi import APIRouter, Depends

from models.requests import CampaignRelevanceRequest
from models.responses import CampaignRankingResponse, CampaignRelevanceResponse, NLPCapabilitiesResponse
from services import nlp_service
from state import AppState, graph_state

from .deps import AUTHED, R422, current_username

router = APIRouter(prefix="/api/v1/nlp", tags=["NLP (campaign relevance)"])


@router.get("/capabilities", response_model=NLPCapabilitiesResponse, responses=AUTHED)
def capabilities(_u: str = Depends(current_username), state: AppState = Depends(graph_state)):
    """Which NLP capabilities the loaded dataset supports, the text audit behind that, and the vocabulary."""
    return nlp_service.capabilities_report(state)


@router.post("/score-relevance", response_model=CampaignRelevanceResponse, responses={**AUTHED, **R422})
def score_relevance(body: CampaignRelevanceRequest, _u: str = Depends(current_username),
                    state: AppState = Depends(graph_state)):
    """Rank creators by campaign relevance (taxonomy/keyword matching). min_score filters the result set."""
    return nlp_service.campaign_relevance(state, body)


@router.post("/campaign-ranking", response_model=CampaignRankingResponse, responses={**AUTHED, **R422})
def campaign_ranking(body: CampaignRelevanceRequest, _u: str = Depends(current_username),
                     state: AppState = Depends(graph_state)):
    """Relevant creators (final_relevance_score >= min_score) ranked by relevance x normalised IC spread."""
    return nlp_service.campaign_ranking(state, body)
