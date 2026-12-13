"""
GraphIQ API (FastAPI).

main.py only wires the application together: settings, the lifespan
handler that builds the per-process state once, exception handlers and the
routers. Business logic lives in services/ and the graphiq_* packages;
request and response contracts live in models/.

    uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2

The settings are validated before anything starts: a missing or placeholder
SECRET_KEY, a wildcard CORS origin or a weak admin password stop the process
with a message naming the variable (never its value). `app` is created on
first access, so importing this module (tests, scripts) needs no secrets.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware

from config import API_VERSION, Settings
from routes import admin, analytics, auth, cache, campaigns, dashboard, evaluation, graph, nlp, optimizer, system
from services.bootstrap import build_state, shutdown_state
from services.errors import ServiceError, Unauthorized
from utils.json_safety import SafeJSONResponse
from utils.logging import configure_logging, get_logger

log = get_logger("main")

DESCRIPTION = """
B2B influencer analytics and portfolio optimization on a unified Independent
Cascade engine. Synthetic dataset (see /api/v1/dataset/metadata).

* Spread = expected number of distinct activated creators, seeds included.
* Costs are INR (`cost_quote`).
* All `/api/v1/*` endpoints need `Authorization: Bearer <token>` from `/api/auth/login`.
* Errors: 401 not authenticated, 403 authenticated but not allowed (disabled
  account, admin-only endpoint), 404 unknown resource, 409 duplicate,
  422 invalid input, 503 graph not loaded or a backing store unavailable.
"""


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = (settings or Settings.from_env()).validate()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Built once per process: user store, Redis, validated graph, engine, analytics, optimizer context.
        state = build_state(settings)
        app.state.graphiq = state
        log.info("GraphIQ API %s started (graph_loaded=%s).", API_VERSION, state.graph_loaded)
        try:
            yield
        finally:
            shutdown_state(state)

    app = FastAPI(title="GraphIQ B2B Influencer Intelligence API", version=API_VERSION, description=DESCRIPTION,
                  lifespan=lifespan, default_response_class=SafeJSONResponse)
    # Explicit trusted origins only (validated: no '*'); preflights from any other origin get 400 and
    # responses carry no Access-Control-Allow-Origin, so browsers block them.
    app.add_middleware(CORSMiddleware, allow_origins=settings.effective_cors_origins(), allow_credentials=True,
                       allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type", "Accept"], max_age=600)

    @app.middleware("http")
    async def _security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(ServiceError)
    async def _service_error(_: Request, exc: ServiceError):
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, Unauthorized) else None
        return SafeJSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _bad_request(_: Request, exc: RequestValidationError):
        # FastAPI's default handler echoes each offending value back ("input"), which for
        # /api/auth/register would reflect the submitted password. Keep only what the
        # OpenAPI ValidationError schema declares: loc, msg and type.
        detail = [{"loc": list(e.get("loc", ())), "msg": str(e.get("msg", "")), "type": str(e.get("type", ""))}
                  for e in exc.errors()]
        return SafeJSONResponse(status_code=422, content={"detail": detail})

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        # Anything not mapped to a ServiceError is a bug. Log it with its traceback
        # server-side; the client gets the documented JSON error shape and nothing
        # about the internals.
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return SafeJSONResponse(status_code=500, content={"detail": "Internal server error."})

    @app.exception_handler(ResponseValidationError)
    async def _bad_response(_: Request, exc: ResponseValidationError):
        log.error("Response failed its schema: %s", exc.errors()[:3])
        return SafeJSONResponse(status_code=500, content={"detail": "Internal error: response failed schema validation."})

    for r in (system.router, auth.router, admin.router, campaigns.router, dashboard.router, graph.router, analytics.router, optimizer.router,
              evaluation.router, nlp.router, cache.router):
        app.include_router(r)
    return app


def __getattr__(name: str):
    """`main:app` for uvicorn: build the application on first access (PEP 562)."""
    if name == "app":
        global app
        app = create_app()
        return app
    raise AttributeError(name)
