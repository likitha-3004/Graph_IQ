from fastapi import APIRouter, Depends, Query

from models.responses import DashboardResponse
from services import dashboard_service
from state import AppState, graph_state

from .deps import AUTHED, R422, current_username

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardResponse, responses={**AUTHED, **R422})
def summary(top: int = Query(default=10, ge=1, le=50), _u: str = Depends(current_username),
            state: AppState = Depends(graph_state)):
    """Dataset metadata, network statistics, top creators by influence score, community statistics, optimizers."""
    return dashboard_service.summary(state, top)
