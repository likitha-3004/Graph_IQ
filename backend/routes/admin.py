from fastapi import APIRouter, Depends, Path

from models.requests import CacheInvalidateRequest
from models.responses import AdminUserItem, AdminUsersResponse, CacheInvalidateResponse
from services import auth_service, cache_service
from state import AppState, get_state, graph_state

from .deps import R401, R403, R404, R422, R503, admin_context

router = APIRouter(prefix="/api/admin", tags=["Admin"])
ADMIN = {**R401, **R403, **R503}
USERNAME = Path(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.\-]+$")


@router.get("/users", response_model=AdminUsersResponse, responses=ADMIN)
def list_users(_ctx: dict = Depends(admin_context), state: AppState = Depends(get_state)):
    """All accounts (no password hashes). Admin only: other users get 403."""
    return auth_service.list_users(state.users)


@router.post("/users/{username}/disable", response_model=AdminUserItem, responses={**ADMIN, **R404, **R422})
def disable_user(username: str = USERNAME, ctx: dict = Depends(admin_context), state: AppState = Depends(get_state)):
    """Disable an account: its tokens stop working (403) and it cannot log in."""
    return auth_service.set_disabled(state.users, ctx["user"], username, True)


@router.post("/users/{username}/enable", response_model=AdminUserItem, responses={**ADMIN, **R404})
def enable_user(username: str = USERNAME, ctx: dict = Depends(admin_context), state: AppState = Depends(get_state)):
    return auth_service.set_disabled(state.users, ctx["user"], username, False)


@router.post("/cache/invalidate", response_model=CacheInvalidateResponse, responses={**ADMIN, **R422})
def invalidate_cache(body: CacheInvalidateRequest = CacheInvalidateRequest(), ctx: dict = Depends(admin_context),
                     state: AppState = Depends(graph_state)):
    """Delete cached optimizer and/or Monte Carlo results (SCAN + UNLINK on GraphIQ keys only;
    the Redis database is never flushed). Not needed after a dataset, probability-model or code
    change: those select a new key namespace automatically. Admin only."""
    return cache_service.invalidate(state, body.scope, ctx["user"]["username"])
