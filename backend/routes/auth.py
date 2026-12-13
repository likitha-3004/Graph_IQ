from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from models.requests import RegisterRequest
from models.responses import LogoutResponse, RegisterResponse, TokenResponse, UserResponse
from services import auth_service
from state import AppState, get_state

from .deps import R401, R403, R409, R422, R503, auth_context

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse, responses={**R401, **R403, **R422, **R503})
def login(form: OAuth2PasswordRequestForm = Depends(), state: AppState = Depends(get_state)):
    """OAuth2 password form (username, password) -> bearer token.
    401 wrong credentials, 403 disabled account, 422 password over 72 bytes."""
    return auth_service.login(state.settings, state.users, form.username, form.password)


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED,
             responses={**R409, **R422, **R503})
@router.post("/signup", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED,
             responses={**R409, **R422, **R503}, include_in_schema=False)
def register(body: RegisterRequest, state: AppState = Depends(get_state)):
    """Create an account: username 3-50 of [A-Za-z0-9_.-]; unique e-mail; password 8-72 characters,
    at most 72 bytes in UTF-8, with a letter and a digit, not containing the username."""
    return auth_service.register(state.settings, state.users, body.username, body.password, body.email)


@router.get("/me", response_model=UserResponse, responses={**R401, **R403, **R503})
def me(ctx: dict = Depends(auth_context)):
    return auth_service.current_user(ctx["user"])


@router.post("/logout", response_model=LogoutResponse, responses={**R401, **R403, **R503})
def logout(ctx: dict = Depends(auth_context), state: AppState = Depends(get_state)):
    """Revoke the presented token (shared across workers) until it would have expired."""
    return auth_service.logout(state.users, ctx["payload"])
