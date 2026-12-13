# GraphIQ API: FastAPI + in-memory NetworkX graph (port 8000).
# No secrets are baked in: SECRET_KEY etc. arrive at runtime via env_file.

# ─── Stage 1: dependencies ───────────────────────────────────────────────
FROM python:3.11-slim AS builder
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
# Install into an isolated prefix so only site-packages + entry points are copied.
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --prefix=/install -r requirements.txt

# ─── Stage 2: runtime ────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN addgroup --system --gid 10001 app && adduser --system --uid 10001 --ingroup app app
COPY --from=builder /install /usr/local

COPY --chown=app:app main.py config.py state.py dataset.py ./
COPY --chown=app:app database/ ./database/
COPY --chown=app:app models/ ./models/
COPY --chown=app:app routes/ ./routes/
COPY --chown=app:app services/ ./services/
COPY --chown=app:app utils/ ./utils/
COPY --chown=app:app scripts/ ./scripts/
COPY --chown=app:app graphiq_data/ ./graphiq_data/
COPY --chown=app:app graphiq_engine/ ./graphiq_engine/
COPY --chown=app:app graphiq_opt/ ./graphiq_opt/
COPY --chown=app:app graphiq_analytics/ ./graphiq_analytics/
COPY --chown=app:app graphiq_nlp/ ./graphiq_nlp/
COPY --chown=app:app b2b_nodes.csv b2b_edges.csv dataset_metadata.json ./

# Writable SQLite store (users, revoked tokens, jobs). Compose mounts the
# named volume graphiq_data here; the directory is owned by the app user so a
# fresh volume inherits writable permissions.
RUN mkdir -p /app/data && chown app:app /app/data
ENV USER_DB_PATH=/app/data/graphiq.db \
    WEB_CONCURRENCY=2
VOLUME ["/app/data"]

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=4).status == 200 else 1)"

# Each worker loads the graph once (~295 MB RSS, ~10 s). Shared state (users,
# revocations, jobs) lives in SQLite, so any worker can serve any request.
# WEB_CONCURRENCY sizes the pool; see docs/DEPLOYMENT.md "Worker sizing".
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port 8000 --workers ${WEB_CONCURRENCY} --proxy-headers --log-level info"]
