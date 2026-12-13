# GraphIQ deployment, infrastructure and security (v6.3.0)

This is the reference for running GraphIQ: what each service is for, every environment variable, the Docker commands, how many workers to run, and the security model. The API contract is in [`API.md`](API.md).

## Architecture

```
browser ──► frontend (Next.js standalone, :3000)
               │  rewrites /api/*, /health, /ready
               ▼
            backend (uvicorn, N workers, :8000)
               ├─ in-memory NetworkX graph (one copy per worker, built from the CSVs)
               ├─ SQLite  /app/data/graphiq.db  (users, revoked tokens, jobs; shared by all workers)
               └─ redis   (optional cache: Monte Carlo spreads and optimizer/comparison results)
```

| Service | Purpose | Required | Persistent data |
|---|---|---|---|
| `backend` | FastAPI API: auth, graph analytics, optimisers, Monte Carlo, NLP | yes | `graphiq_data` volume (SQLite) |
| `frontend` | Dashboard. The only thing the browser talks to; it proxies the API, so browser calls are same-origin | yes | none |
| `redis` | Caches Monte Carlo spread estimates and optimizer/comparison results between requests and workers. Compose profile `cache` | no | none (cache only: no AOF, no RDB) |

Nothing waits for Redis. If it is not running, or goes away mid-request, the backend computes without it and returns identical results, just slower.

### Architecture decision: Neo4j (Option B, removed)

GraphIQ used to ship a Neo4j container, an `import_neo4j.py` bulk importer and Neo4j credentials. Phase 8 removed all of it.

- **No API path queried Neo4j.** Every analytics, optimisation and simulation call already ran on the in-memory NetworkX graph. Neo4j was a write-only copy.
- **The in-memory graph is the right size.** 4,500 nodes and about 18,000 edges take roughly 300 MB per worker and load in about 10 s. Influence maximisation needs millions of neighbour lookups per request, which are far faster in process than over Bolt.
- **The CSVs plus `dataset_metadata.json` are the source of truth.** Their fingerprint is validated at startup and appears in `/ready` and in every cache key. A second store would add a consistency problem without adding a query.
- **The cost was real.** A 1 GB heap, a 60–90 s startup dependency that blocked the backend, a hardcoded password in Compose, and the same password published in the README.

**Removed:** the `neo4j` service and its volumes, `backend/import_neo4j.py`, `backend/data/legacy/import_neo4j_v1.py`, the `NEO4J_*` settings, and the root `dockerfile.yaml` (an unused, outdated single-stage Dockerfile that Compose never referenced).

**If graph queries are needed later:** add a repository interface in `database/`, take credentials from the environment only, make the dependency optional in the same way as Redis, and do not put it on the startup path.

## Quick start (Docker Compose)

```bash
cp backend/.env.example backend/.env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into SECRET_KEY in backend/.env
cp .env.example .env                                            # optional: ports, workers, Redis password

docker compose up -d --build                  # backend + frontend
docker compose ps                             # wait until backend is "healthy"
open http://localhost:3000
```

With the optional cache:

```bash
# set REDIS_PASSWORD in ./.env first (the redis service refuses to start without one)
docker compose --profile cache up -d --build
```

### Docker command reference

| Task | Command |
|---|---|
| Build and start | `docker compose up -d --build` |
| Start with the Redis cache | `docker compose --profile cache up -d --build` |
| Status and health | `docker compose ps` |
| Readiness detail | `curl -s http://127.0.0.1:8000/ready` |
| Logs | `docker compose logs -f backend` |
| Restart (users persist) | `docker compose restart backend` |
| Change worker count | set `WEB_CONCURRENCY` in `./.env`, then `docker compose up -d backend` |
| Create an admin | `docker compose exec backend python scripts/manage_users.py create-admin <name>` |
| List users | `docker compose exec backend python scripts/manage_users.py list` |
| Disable or enable a user | `docker compose exec backend python scripts/manage_users.py disable <name>` (or `enable`) |
| Reset a password | `docker compose exec backend python scripts/manage_users.py set-password <name>` |
| Back up the user store | `docker compose exec backend python -c "import sqlite3; s=sqlite3.connect('/app/data/graphiq.db'); d=sqlite3.connect('/app/data/backup.db'); s.backup(d)"` then `docker compose cp backend:/app/data/backup.db .` |
| Stop, keep data | `docker compose down` |
| Stop and **delete all users** | `docker compose down -v` |

`manage_users.py` prompts for passwords with `getpass`. For automation, pass the password in `GRAPHIQ_NEW_PASSWORD` instead. It never prints a password or a hash.

### Images

| Image | Base | Runs as | Health check |
|---|---|---|---|
| `graphiq-backend` | `python:3.11-slim`, multi-stage (build tools only in the builder) | uid 10001 `app` | `GET /ready` must return 200 |
| `graphiq-frontend` | `node:22-alpine`, multi-stage, Next.js `standalone` output | `app` | `GET /` |

Startup order: `frontend` waits for `backend` to be healthy, which means the graph is loaded and the user store has been migrated. `backend` depends on nothing.

The backend port is published on `127.0.0.1` only. The dashboard reaches the API over the Compose network. To expose the API itself, put a TLS-terminating reverse proxy in front of it and set `ENVIRONMENT=production` with https `CORS_ORIGINS`.

The frontend's proxy target is fixed at build time (Next.js resolves rewrites during `next build`). Compose passes `BACKEND_INTERNAL_URL=http://backend:8000`. For another topology, rebuild with `--build-arg BACKEND_INTERNAL_URL=...`.

## Local development without Docker

```bash
cd backend && pip install -r requirements.txt && cp .env.example .env   # set SECRET_KEY
uvicorn main:app --port 8000 --reload
cd b2b-influencer-dashboard && npm install && npm run dev                # proxies to 127.0.0.1:8000
```

In `ENVIRONMENT=development` with `CORS_ORIGINS` empty, the API trusts `http://localhost:3000` and `http://127.0.0.1:3000`.

## Environment reference

### `backend/.env` (application, read by `config.Settings.from_env`)

Startup fails with a clear `ConfigError` (never a stack trace containing values) if any rule below is broken.

| Variable | Default | Rule / purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | `development` or `production`. Production requires `CORS_ORIGINS`, all https. |
| `SECRET_KEY` | *(none)* | **Required.** At least 32 characters; placeholder text is refused. Signs JWTs. |
| `ALGORITHM` | `HS256` | `HS256`, `HS384` or `HS512`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | 5–1440. |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | *(empty)* | Both or neither. When set, the admin is created or updated at every start (password at least 12 characters, at most 72 bytes). When empty, no admin is created. |
| `CORS_ORIGINS` | *(empty)* | Comma-separated exact origins. `*` is refused because credentials are allowed. |
| `USER_DB_PATH` | `./data/graphiq.db` | SQLite file. Compose sets `/app/data/graphiq.db`. |
| `LEGACY_USERS_FILE` | *(empty)* | Set only to import an old `users.json` once. |
| `REDIS_ENABLED` | `true` | `false` skips Redis entirely. |
| `REDIS_URL` | *(empty)* | `redis://` or `rediss://` URL; overrides the host fields. |
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_DB` | `localhost` / `6379` / `0` | Compose overrides the host to `redis`. |
| `REDIS_USERNAME` / `REDIS_PASSWORD` | *(empty)* | ACL user and password. Compose passes `REDIS_PASSWORD` from `./.env`. |
| `REDIS_SSL` | `false` | TLS to Redis. |
| `REDIS_TIMEOUT_S` | `1.0` | Connect and socket timeout, 0.1–10 s. |
| `SPREAD_CACHE_TTL` | `3600` | Monte Carlo cache entry lifetime, 60–604800 s. |
| `OPTIMIZER_CACHE_TTL` | `900` | Optimizer/comparison result lifetime, 60–604800 s. Keys are versioned, so this only bounds memory. |
| `CACHE_LOCK_TTL_S` | `300` | Single-flight lock lifetime, 5–3600 s (a crashed owner's lock expires). |
| `CACHE_LOCK_WAIT_S` | `120` | How long an identical request waits for another worker's result, 0–3600 s, before computing itself. |
| `USER_STORE_REDIS_URL` | empty | Persistent Redis (e.g. Upstash, `rediss://…`, eviction off) that keeps a copy of the SQLite user store so accounts, campaigns and runs survive restarts on hosts with an ephemeral disk. Empty disables it. |
| `USER_STORE_SNAPSHOT_INTERVAL_S` | `5` | How often (1–300 s) the store is checked for changes and re-uploaded. |
| `REDIS_KEY_PREFIX` | `graphiq` | Namespace when several deployments share a Redis. |
| `JOB_WORKERS` | `2` | Background-job threads per worker, 1–16. |
| `MAX_CONCURRENT_OPTIMIZATIONS` | `2` | Synchronous optimizations running at once per worker, 1–32. Further requests wait. |
| `OPTIMIZATION_QUEUE_TIMEOUT_S` | `15` | How long a request waits for an optimizer slot before receiving 503 (pointing to the background-job API). |
| `METRICS_CACHE_ENABLED` | `true` | Load graph metrics from the on-disk cache instead of recomputing them in every worker. |
| `METRICS_CACHE_DIR` | *(empty)* | Cache directory. Empty means `<directory of USER_DB_PATH>/cache`, which is `/app/data/cache` on the Docker volume. |
| `LOG_LEVEL` | `INFO` | |
| `NLP_VOCABULARY_PATH` | *(empty)* | Custom campaign vocabulary. |

### `./.env` (Compose interpolation only)

| Variable | Default | Purpose |
|---|---|---|
| `FRONTEND_PORT` | `3000` | Host port for the dashboard. |
| `BACKEND_PORT` | `8000` | Host port for the API (loopback only). |
| `WEB_CONCURRENCY` | `2` | Uvicorn worker processes. |
| `REDIS_PASSWORD` | *(empty)* | Required with `--profile cache`. Given to both Redis and the backend. |
| `REDIS_ENABLED` | `true` | Set to `false` when not running the cache, to skip the 1 s connection attempt at startup. |

Both `.env` files are git-ignored. The committed `.env.example` files contain placeholders only, and `tests/test_security.py` fails if a real-looking value appears in them.

## Workers and shared state

Each uvicorn worker is a separate process and builds its own graph at startup. That is the only per-worker state, and it is deterministic.

- **Users, revoked tokens and jobs** live in SQLite: WAL mode, a busy timeout, one connection per operation, and `BEGIN IMMEDIATE` for writes and migrations. A user registered on worker A can log in on worker B immediately. A token revoked on A is rejected by B.
- **No module-global mutable user data.** The Phase 5 in-memory `_users_db` and `users.json` are gone.
- **Same dataset, same results.** Every worker validates the same dataset fingerprint. Partition, PageRank and Monte Carlo use fixed seeds. `/ready` exposes `state_digest` (sha256 over fingerprint, modularity, partition and PageRank) and `worker_pid`, so you can confirm all workers agree: `for i in $(seq 20); do curl -s :8000/ready; done | grep -o '"state_digest":"[^"]*"' | sort -u` must print one line.
- **Cache keys are versioned** by engine version, dataset hash, probability-model hash, method, simulation count and seed. A dataset change can never serve a stale result.

### Worker sizing (measured)

Measured on a 2-vCPU, 8 GB Linux host with the full dataset (December 2026):

| Workers | Total RSS | First start on a dataset (metrics computed) | Later starts (metrics cache) |
|---|---|---|---|
| 1 | ~295 MB | ~10 s | ~1 s |
| 2 | ~630 MB | ~11 s | ~2.2 s |
| 4 | ~1.2 GB | ~22 s before Phase 10 (every worker computed); now one worker computes while the others wait | a few seconds |

Since Phase 10, only one worker computes the graph metrics for a given dataset and configuration. The result is written to `METRICS_CACHE_DIR` on the data volume, and every other worker and every later restart loads it. Memory per worker is unchanged, because each still holds its own read-only graph.

Each worker costs about 300 MB and one CPU-second-heavy startup. Optimisation and Monte Carlo are CPU-bound, so more workers than cores add memory without adding throughput.

**Rule:** `WEB_CONCURRENCY = min(CPU cores, floor((memory limit − 150 MB) / 320 MB))`. The default of **2** fits a 1 GB container on 2 cores. Use 1 below 768 MB. Long `/compare` runs go to background jobs (`JOB_WORKERS` threads per worker) so they do not block a worker's event loop.

A worker that crashes is restarted by the uvicorn supervisor and rebuilds identical state (verified: same `state_digest` after `kill -9`).

## Lifespan

On startup each worker, in order:

1. validates settings (refuses to start on an unsafe configuration),
2. opens and migrates the SQLite store, and provisions the admin if one is configured,
3. loads and validates the dataset, then builds the graph, communities and PageRank once,
4. connects to Redis if enabled (bounded timeout; failure means "no cache"),
5. starts the job runner.

On shutdown (SIGTERM, `docker compose stop`): the job runner stops accepting work, running jobs are asked to cancel and are joined for up to 10 s, and the Redis connection is closed. `stop_grace_period` is 20 s.

| Probe | Meaning |
|---|---|
| `GET /health` | Liveness: the process answers. Always 200 while it runs. |
| `GET /ready` | Readiness: graph loaded, dataset valid, user store reachable. Returns 503 with the same body if not. Also reports `redis` (`connected`, `unavailable`, `disabled`), `user_store_schema`, `state_digest` and `worker_pid`. |

## Security model

| Area | Behaviour |
|---|---|
| Secrets | No secret has a default in code, Compose, Dockerfiles or docs. `SECRET_KEY` is mandatory and validated. Redis gets its password on stdin, so it is not in the process list. |
| Passwords | bcrypt cost 12. 8–72 UTF-8 bytes, a letter and a digit, no surrounding whitespace, not containing the username. Over 72 bytes is a 422, never a 500 or a silent truncation. The dashboard applies the same rules before submitting. |
| Enumeration | Unknown users are checked against a dummy hash. Login failures always say "Incorrect username or password". |
| Tokens | `sub`, `jti`, `iat`, `nbf`, `exp`, `iss`, `aud` all required. Algorithm pinned. Revocation on logout. Expiry 60 min by default. |
| 401 vs 403 | 401: not authenticated (missing, bad, expired or revoked token, or wrong password). 403: authenticated but not allowed (non-admin on `/api/admin/*`, or a disabled account). |
| Admin | None by default. Created from env (both variables set) or by the CLI. An admin cannot disable themselves. |
| Validation errors | 422 bodies carry only `loc`, `msg` and `type`, never the submitted value. |
| CORS | Explicit origins only; `*` refused. Untrusted preflights get 400 with no `Access-Control-Allow-Origin`. Production requires https origins. |
| Headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`. |
| Containers | Non-root users. No build tools in runtime images. `.env`, databases and `users.json` are excluded by `.dockerignore`. |
| Logs | Redis targets are logged without credentials. No password, hash, token or key is logged (verified by searching the deployment logs for each secret). |

### Credential rotation (Phase 8)

The repository history contained published values: the old default admin password, the Neo4j password, default `SECRET_KEY` strings in old code and docs, bcrypt hashes in `backend/users.json`, and a committed SQLite database.

- All of them are removed from the working tree, and `.gitignore` now covers `users.json`, `*.db`, `*.sqlite*` and key files.
- The local admin password was rotated (`backend/.env`), and the database hash is updated on the next start.
- Neo4j credentials are gone with the service.
- The local `SECRET_KEY` was never published and was kept.
- **Still to do by the owner:**
  1. Any account whose hash was in `users.json` should reset its password with `manage_users.py set-password <name>`.
  2. Rewriting git history is a destructive, owner-level decision: `git filter-repo --path backend/users.json --path backend/b2b_platform.db --invert-paths` plus `--replace-text` for the old literals, then a force-push and fresh clones. Until then, treat every value that was ever committed as public. That is why each one has been rotated or retired rather than relied on.

## Recovery

| Situation | What to do |
|---|---|
| Backend not ready (`/ready` 503) | Read `graph_error` and `user_store` in the `/ready` body and `docker compose logs backend`. The API stays up for auth and health while the graph is unavailable. |
| Dataset files changed or replaced | Restart the backend. The fingerprint changes, so the metrics cache and every Redis key change with it; no manual invalidation is needed. With `STRICT_DATA_VALIDATION=true` (the default) an invalid dataset is refused, not served. |
| Metrics cache suspected corrupt | Nothing required: a corrupt or mismatched file is detected and recomputed on the next start. To force it, delete `/app/data/cache/metrics-*.json` and restart. |
| Stale cache lock after a crash | A lock older than 15 minutes is taken over automatically. |
| A job was interrupted by a restart | It is marked failed on the next start (only if its worker process is gone). Retry it: `POST /api/v1/jobs/{id}/retry`. |
| Optimizer answering 503 "busy" | Raise `MAX_CONCURRENT_OPTIMIZATIONS` or `WEB_CONCURRENCY` within the memory rule above, or use the background-job API for comparisons. |
| Redis down | Nothing required; results are identical without it. `/ready` shows `redis: unavailable`. |
| Back up users, campaigns and history | `docker compose exec backend python -c "import sqlite3; s=sqlite3.connect('/app/data/graphiq.db'); d=sqlite3.connect('/app/data/backup.db'); s.backup(d)"`, then `docker compose cp backend:/app/data/backup.db ./backup.db`. Online-safe: SQLite's backup API copies a consistent snapshot. |
| Restore | `docker compose stop backend`, then `docker compose cp ./backup.db backend:/app/data/graphiq.db`, then `docker compose start backend`. Schema migrations run automatically if the backup is older. |
| Lost or leaked `SECRET_KEY` | Set a new one and restart. Every issued token becomes invalid and users sign in again; no data is affected. |
| Admin locked out | `docker compose exec backend python scripts/manage_users.py set-password <admin>` (or `create-admin`). |

## Verification record (Phase 10)

Run on 9 December 2026 against production builds (backend uvicorn with 2 workers, Next.js standalone server):

| Check | Result |
|---|---|
| `ENVIRONMENT=production` without `CORS_ORIGINS`, or with an http origin | Refused at startup with `ConfigError` naming the variable |
| Production with an https origin | Ready; first worker computed the metrics, the second loaded them (`metrics: computed` / `metrics: cache`) |
| CORS (production) | Trusted https origin: 200 with ACAO. `http://localhost:3000`: 400, no ACAO. |
| Security headers, unauthenticated campaign list | nosniff, DENY, no-referrer, no-store; 401 |
| Secrets in logs | None |
| Startup, 2 workers | Cold about 11 s (same as before); warm 2.05–2.22 s (was 10.5–12.9 s) |
| Backend suite | 582 passed |
| Frontend | 86 passed; `tsc` clean; production build |
| Phase 9 journey (17 steps) and Phase 10 walkthrough (14 steps), real browser | 17/17 and 14/14 |

## Verification record (Phase 8)

Run in a clean environment: fresh copy, empty database, 2 workers, password-protected Redis, and the frontend's standalone build serving the API through its proxy.

| Check | Result |
|---|---|
| Backend suite | 339 passed (includes 45 security tests) |
| Frontend | vitest 68 passed; `tsc` clean; `next build` with standalone output |
| `/health`, `/ready` through the frontend proxy | 200; `ready: true`, `redis: connected`, schema 2 |
| `state_digest` across workers | 2 workers, 1 digest; still 1 after a worker was killed and respawned |
| Register, login on both workers, `/me` | 201; 200 ×6; profile returned |
| Duplicate email (different case), 73-byte password, password containing the username | 409, 422, 422 (no value echoed) |
| No token / analyst on admin route / wrong password | 401 / 403 / 401 |
| Restart backend | Users persist; previously issued token still valid |
| Admin from env: list, disable (login then 403), enable | All as expected |
| CELF optimisation | 200 in ~0.6 s |
| Monte Carlo (500 simulations, seed 7) | Identical spread on every call across workers; one versioned key, TTL 3600 |
| Redis killed mid-run | `/ready` reports `redis: unavailable`; results identical; optimisation still 200 |
| Cold start with Redis unreachable | Ready in ~10 s (1 s timeout, no hang) |
| CORS | Trusted origin: 200 with ACAO and credentials. Untrusted: 400, no ACAO. |
| SIGTERM | Graceful: "Application shutdown complete" for each worker |
| Secrets in logs | None found |
| `docker compose config` | Valid, with and without the `cache` profile |

**Not run here:** `docker compose up` itself. The build environment's network policy blocks pulls from Docker Hub, so the base images (`python:3.11-slim`, `node:22-alpine`, `redis:7-alpine`) could not be fetched. Everything the images run was exercised directly, as listed above. Run `docker compose --profile cache up -d --build` once on a machine with registry access, then repeat the `/ready` and register/login checks.


## Result caching (Redis)

What is cached, and where:

| Result | Where | Key / version | Lifetime |
|---|---|---|---|
| Graph, PageRank, betweenness, closeness, degree, Louvain | In memory per worker, plus the versioned disk metrics cache (`METRICS_CACHE_DIR`) | dataset fingerprint, analytics config hash, engine version, probability model | until the dataset or configuration changes |
| Monte Carlo spread (`/evaluate/monte-carlo`, `/evaluate/marginal-gain`, optimizer evaluation) | Redis | `graphiq:spread:<engine>:<dataset>:<model>:<method>:<simulations>:<seed>:<seed-set hash>` | `SPREAD_CACHE_TTL` |
| Optimizer portfolio (every `/optimize*` endpoint, comparison per algorithm, campaign runs) | Redis | `graphiq:v1:optimizer:<dataset>:<model>:<engine>:<code hash>:<algorithm>:<sha256 of the inputs>` | `OPTIMIZER_CACHE_TTL` |

The analytics are not put in Redis: they are already served from memory in a few milliseconds.

* **Inputs in the optimizer key:** the whole request (budget, filters, max seeds, locked seeds, active_only, algorithm options), the optimizer and evaluation worlds (simulation counts and seeds) and the analytics state digest. The code hash covers `graphiq_opt`, `graphiq_engine`, `graphiq_analytics`, the optimization service and the response models.
* **Invalidation:** a new dataset, probability model, engine version or code version selects a new namespace on restart, and old entries expire by TTL. To clear entries explicitly, an admin can call `POST /api/admin/cache/invalidate` with `{"scope": "optimizer" | "spread" | "all"}`. This uses SCAN + UNLINK on GraphIQ keys only and never flushes the database.
* **Fresh computation:** send `"use_cache": false` in any optimizer, comparison, Monte Carlo or marginal-gain request. Results are deterministic for identical inputs; a fresh run with the same `random_seed` reproduces the cached numbers. Use a different `random_seed` for an independent Monte Carlo experiment.
* **Responses:** `cached: true` marks a result served from the cache. `execution_time_ms` then reports the original computation time.
* **Concurrency:** identical requests that arrive together compute once. A per-key lock serialises threads within a worker. Across workers, a Redis lock (`SET NX PX` with an owner token, released by compare-and-delete) coordinates them. Waiters take the stored result, or compute themselves after `CACHE_LOCK_WAIT_S`, or as soon as a crashed owner's lock expires.
* **Failures:** a Redis error is never a hit. Connection, serialization, invalidation and lock errors are counted separately, and the request is computed normally.
* **Observability:** `GET /api/v1/cache/stats` and `GET /api/v1/cache/health` (signed-in users) report per-worker counters: requests, hits, misses, hit ratio, bypasses, stores, errors by category, Redis latency p50/p95, single-flight waits, and computation time saved. They never report connection details or cache contents.


## Durable user store on hosts with an ephemeral disk

Render's free web services discard the filesystem on every restart, redeploy and spin-down, so the SQLite user store (`USER_DB_PATH`) would start empty each time and registered users would be unable to log in. Set `USER_STORE_REDIS_URL` to a persistent Redis, such as an Upstash free database with eviction turned off. It must be a different instance from the result cache, which evicts keys.

* **Startup:** if the local database file does not exist, the last snapshot is downloaded, its SHA-256 and SQLite integrity are checked, and it is written in place before the store opens. An existing local file is never overwritten.
* **While running:** every `USER_STORE_SNAPSHOT_INTERVAL_S` seconds the database and its WAL are checked for changes. A consistent copy is then taken with SQLite's backup API, compressed, and uploaded only if its content changed. A final upload happens on graceful shutdown (SIGTERM).
* **Failure safety:** if the snapshot cannot be read at startup (Redis unreachable, or the data is corrupt), the service starts with an empty store and uploads nothing for the life of that process, so the saved copy is never replaced by an empty one. Upload failures are retried on the next change.
* **Window:** a hard crash can lose at most the changes from the last few seconds.
* **Keys:** `<REDIS_KEY_PREFIX>:userstore:v1:data` (compressed bytes) and `:meta` (sha256, size, saved_at). The snapshot holds bcrypt password hashes and email addresses, so use a TLS (`rediss://`) URL and keep it secret.
* **Status:** `GET /api/v1/cache/health` reports `user_store_backup` (restore result, upload count, last save time; never the URL's credentials).
