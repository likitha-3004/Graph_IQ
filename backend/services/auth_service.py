"""
Authentication and authorization.

* Passwords: bcrypt (cost 12). bcrypt only uses the first 72 bytes, so longer
  passwords are rejected with 422 before hashing or checking, never silently
  truncated and never a 500.
* Tokens: JWT signed with SECRET_KEY (HS256 by default), carrying sub, jti,
  iat, nbf, exp, iss and aud. All of them are required on decode; expiry is
  capped by configuration (ACCESS_TOKEN_EXPIRE_MINUTES <= 24 h).
* Logout revokes the jti in the shared SQLite store until the token expires.
* 401 = not authenticated (missing, invalid, expired or revoked token, wrong
  password); 403 = authenticated but not allowed (disabled account, or an
  admin-only endpoint for a non-admin).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt

from config import BCRYPT_MAX_BYTES, JWT_AUDIENCE, JWT_ISSUER, Settings
from database import DuplicateUserError, UserRepository, UserStoreError
from models.responses import (
    AdminUserItem,
    AdminUsersResponse,
    LogoutResponse,
    RegisterResponse,
    TokenResponse,
    UserResponse,
)

from utils.logging import get_logger

from .errors import Conflict, Forbidden, InvalidInput, NotFound, ServiceUnavailable, Unauthorized

log = get_logger("auth")

BCRYPT_ROUNDS = 12
_INVALID = "Could not validate credentials. Please log in."


def password_too_long(plain: str) -> bool:
    return len(plain.encode("utf-8")) > BCRYPT_MAX_BYTES


def hash_password(plain: str) -> str:
    if password_too_long(plain):
        raise InvalidInput(f"Password must be at most {BCRYPT_MAX_BYTES} bytes in UTF-8.")
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    if password_too_long(plain):
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# A real hash to compare against when the user does not exist, so a wrong username
# takes as long as a wrong password (no user enumeration by timing).
_DUMMY_HASH = bcrypt.hashpw(b"graphiq-timing-equaliser", bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def _issue(settings: Settings, username: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": username, "jti": uuid.uuid4().hex, "iat": int(now.timestamp()), "nbf": int(now.timestamp()),
               "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
               "iss": JWT_ISSUER, "aud": JWT_AUDIENCE}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def _store(fn):
    """Run a repository call; a database failure becomes HTTP 503, never a fake success."""
    try:
        return fn()
    except UserStoreError as exc:
        log.error("User store unavailable: %s", exc)
        raise ServiceUnavailable("User store unavailable. Try again shortly.") from exc


def login(settings: Settings, repo: UserRepository, username: str, password: str) -> TokenResponse:
    if not username or not password:
        raise InvalidInput("Username and password are required.")
    if password_too_long(password):
        raise InvalidInput(f"Password must be at most {BCRYPT_MAX_BYTES} bytes in UTF-8.")
    user = _store(lambda: repo.get_user(username))
    ok = verify_password(password, user["password_hash"] if user else _DUMMY_HASH)
    if not user or not ok:
        raise Unauthorized("Incorrect username or password.")
    if user.get("disabled"):
        raise Forbidden("This account is disabled. Contact an administrator.")
    return TokenResponse(access_token=_issue(settings, user["username"]), username=user["username"],
                         expires_in_minutes=settings.access_token_expire_minutes)


def register(settings: Settings, repo: UserRepository, username: str, password: str,
             email: Optional[str]) -> RegisterResponse:
    try:
        user = _store(lambda: repo.create_user(username, hash_password(password), email))
    except DuplicateUserError as exc:
        what = "Email" if str(exc) == "email" else "Username"
        raise Conflict(f"{what} already exists.") from exc
    return RegisterResponse(message=f"User '{user['username']}' registered successfully.",
                            access_token=_issue(settings, user["username"]), username=user["username"],
                            expires_in_minutes=settings.access_token_expire_minutes)


def decode(settings: Settings, repo: UserRepository, token: str) -> dict:
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.jwt_algorithm], audience=JWT_AUDIENCE, issuer=JWT_ISSUER,
            options={"require_exp": True, "require_iat": True, "require_nbf": True, "require_sub": True,
                     "require_jti": True, "require_aud": True, "require_iss": True},
        )
    except JWTError as exc:
        raise Unauthorized(_INVALID) from exc
    sub, jti = payload.get("sub"), payload.get("jti")
    if not sub or not jti:
        raise Unauthorized(_INVALID)
    if _store(lambda: repo.is_revoked(jti)):
        raise Unauthorized("Token has been revoked. Please log in again.")
    user = _store(lambda: repo.get_user(sub))
    if not user:
        raise Unauthorized(_INVALID)
    if user.get("disabled"):
        raise Forbidden("This account is disabled. Contact an administrator.")
    return {"user": user, "payload": payload}


def require_admin(ctx: dict) -> dict:
    if ctx["user"].get("role") != "admin":
        raise Forbidden("Administrator role required.")
    return ctx


def current_user(user: dict) -> UserResponse:
    return UserResponse(username=user["username"], email=user.get("email"), role=user["role"],
                        created_at=user["created_at"])


def logout(repo: UserRepository, payload: dict) -> LogoutResponse:
    exp = int(payload["exp"])
    _store(lambda: repo.revoke_token(payload["jti"], exp))
    until = datetime.fromtimestamp(exp, tz=timezone.utc).replace(microsecond=0).isoformat()
    return LogoutResponse(message="Token revoked.", revoked_until=until)


# ── administration ──────────────────────────────────────────────────────────
def list_users(repo: UserRepository) -> AdminUsersResponse:
    rows = _store(repo.list_users)
    return AdminUsersResponse(count=len(rows), items=[
        AdminUserItem(username=r["username"], email=r.get("email"), role=r["role"], disabled=bool(r["disabled"]),
                      created_at=r["created_at"]) for r in rows])


def set_disabled(repo: UserRepository, acting: dict, username: str, disabled: bool) -> AdminUserItem:
    if disabled and username.lower() == acting["username"].lower():
        raise InvalidInput("Administrators cannot disable their own account.")
    if not _store(lambda: repo.set_disabled(username, disabled)):
        raise NotFound(f"No user named {username!r}.")
    u = _store(lambda: repo.get_user(username))
    return AdminUserItem(username=u["username"], email=u.get("email"), role=u["role"], disabled=bool(u["disabled"]),
                         created_at=u["created_at"])
