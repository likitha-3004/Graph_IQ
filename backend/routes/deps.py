"""Shared route dependencies and documented error responses."""
from __future__ import annotations

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from models.responses import ErrorResponse
from services import auth_service
from state import AppState, get_state

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

R401 = {401: {"model": ErrorResponse, "description": "Missing, invalid, expired or revoked token"}}
R403 = {403: {"model": ErrorResponse, "description": "Authenticated but not allowed (disabled account or role)"}}
R404 = {404: {"model": ErrorResponse, "description": "Resource not found"}}
R409 = {409: {"model": ErrorResponse, "description": "Conflict (already exists)"}}
R422 = {422: {"description": "Invalid input (validation error)"}}
R503 = {503: {"model": ErrorResponse, "description": "Graph not loaded or a backing store is unavailable"}}
AUTHED = {**R401, **R403, **R503}


def auth_context(token: str = Depends(oauth2_scheme), state: AppState = Depends(get_state)) -> dict:
    """Validated token: {'user': row, 'payload': claims}. 401 on any failure, 503 if the user store is down."""
    return auth_service.decode(state.settings, state.users, token)


def current_username(ctx: dict = Depends(auth_context)) -> str:
    return ctx["user"]["username"]


def admin_context(ctx: dict = Depends(auth_context)) -> dict:
    """Like auth_context, plus 403 unless the user has the admin role."""
    return auth_service.require_admin(ctx)
