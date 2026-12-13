# GraphIQ API — v6.3.0 contract

**Frontend redesign (still 6.3.0, additive, no calculation changed):**
- `GET /api/v1/analytics/rankings` also takes `min_cost` and `max_cost` (stored `cost_quote`, INR, ≥ 0) and `min_influence_score` (0–1), applied before sorting and paging and echoed in `filters`; 422 when `min_cost` > `max_cost`.
- Typed models for previously free-form objects (same JSON): `DegreeStats` (`GraphStatsResponse.in_degree`/`out_degree`), `PagerankMethod`, `BetweennessInfo`, `ClosenessMethod`, `LouvainMethod` (`AnalyticsSummaryResponse`), `ProbabilityModelInfo` (`probability_model` in engine info, Monte Carlo and evaluation responses). Methodology models accept extra documented keys.

**UI audit (still 6.3.0, additive, no calculation changed):**
- `GET /api/v1/analytics/rankings` takes `search` (≤100 characters; case-insensitive substring of the creator ID or name, applied before sorting and paging). `position` is within the filtered set; `global_rank` and `value` are unchanged. `filters.search` echoes it.
- `rank_by=degree_centrality` is accepted, and `RankingItem` / `NodeSummary` carry `degree_centrality` (the stored value, rounded to 6 places).
- `CompareResponse.failures` maps an algorithm key to a generic message when that optimizer raised an unexpected error; the others still return, and `ranking_by_expected_spread` lists only successful ones. Input errors (422) and cancellation still fail the whole request; if every optimizer fails the response is a JSON 500.
- `DashboardResponse.network.active_nodes` counts creators with `account_active`.
- `DashboardResponse.network`, `.communities`, `.analytics` and `CommunitiesResponse.distribution` are now typed models (`DashboardNetwork`, `ComponentStats`, `DashboardCommunities`, `CommunityDistribution`, `DashboardAnalytics`) instead of free-form objects. The JSON is unchanged.

**v6.3.0 (Phase 10):** per-user **campaigns** with saved settings, portfolio and run history (`/api/v1/campaigns`); `GET /api/v1/jobs` and `POST /api/v1/jobs/{id}/retry`; job execution metadata (`duration_s`, `attempt`, `retry_of`, `campaign_id`); `/ready` reports `graph_metrics` (`cache` or `computed`); synchronous optimizations are bounded per worker and answer 503 when the limit is reached.

**Phase 9:** `POST /api/v1/optimize/compare/jobs` now validates locked seeds and the budget before queuing (422, as on the synchronous `/compare`), and unexpected errors return JSON 500 bodies.

**v6.2.0 (Phase 8):** registration requires a unique `email`; password policy tightened; 403 for authenticated-but-forbidden requests and disabled accounts; new `/api/admin/users` endpoints; `/ready` reports `user_store_schema`, `state_digest` and `worker_pid`; 422 bodies no longer echo submitted values. Deployment and security are in [`DEPLOYMENT.md`](DEPLOYMENT.md).

The source of truth is the OpenAPI document. You can read it at `/docs` or `/openapi.json` when the server is running, and a committed copy lives at `backend/openapi.json`. The frontend types in `app/lib/api-schema.ts` are generated from that copy:

```bash
python backend/scripts/export_openapi.py > backend/openapi.json
npx openapi-typescript backend/openapi.json -o b2b-influencer-dashboard/app/lib/api-schema.ts
```

`tests/test_api_contracts.py::test_committed_openapi_matches_app` fails if the committed copy drifts from the code, so the generated TypeScript cannot silently go stale.

## Layout

| Layer | Folder | Responsibility |
|---|---|---|
| Config | `config.py` | `Settings.from_env()` and the hard API limits |
| State | `state.py` | `AppState`, built once per process by the lifespan handler |
| Persistence | `database/` | SQLite user, token-revocation and job store; dataset loading |
| Contracts | `models/` | Pydantic request and response models (`extra="forbid"`, no NaN or Inf) |
| Logic | `services/` | All business logic; raises typed `ServiceError`s |
| HTTP | `routes/` | Parse, depend, call one service function, return its model. No logic. |
| Utilities | `utils/` | JSON safety, logging, Redis connection |

`main.create_app(settings)` builds the app. It uses a lifespan context (not `on_event`), registers one exception handler for each `ServiceError` kind, and sets `SafeJSONResponse` as the default response class. That class serialises with `allow_nan=False` after mapping non-finite floats to `null`.

## Status codes

| Code | Meaning |
|---|---|
| 401 | Missing, invalid, expired or revoked token; wrong password. Sent with `WWW-Authenticate: Bearer`. |
| 403 | Authenticated, but not allowed: a non-admin calling `/api/admin/*`, or a disabled account (on login and on every authenticated call). |
| 404 | A path resource is unknown: node, community, edge or job. A job owned by another user is also reported as 404. |
| 409 | Username or email already registered (case-insensitive). |
| 422 | The request body or query failed validation. This covers unknown seed IDs inside a body, an unknown algorithm, an unknown niche or industry, and out-of-range limits. `detail` is a list of `{loc, msg, type}`. The submitted value (`input`) is deliberately not echoed, so a rejected password never comes back in a response. |
| 503 | The optimizer is at its concurrency limit (`MAX_CONCURRENT_OPTIMIZATIONS`; retry or use a background job), the graph is not loaded, or the user or job store is unreachable (the message is generic; the database error is logged server-side). `/ready` returns 503 with its full body. |
| 500 | An unexpected server error, including a response that failed its own schema. Always JSON `{"detail": "Internal server error."}`; the cause is logged server-side and never sent to the client. |

## Limits

| Input | Rule |
|---|---|
| `budget` | > 0 and ≤ 100,000,000 (₹) |
| `num_simulations` | 10–500 (default 500) |
| `locked_seed_ids` | up to 50 unique existing creators; active unless `active_only=false`; total cost ≤ budget; count ≤ `max_seeds` |
| `top_n` (NLP) | 1–100 |
| `min_score` (NLP) | 0–1; creators below it are removed server-side |
| `max_nodes` (graph sample) | 1–400 |
| `page_size` (rankings, communities) | 1–200 |
| `top` (dashboard) | 1–100 |
| `seed_ids` | 1–1000 IDs; each must exist |
| keywords | up to 20, each 1–50 characters, not blank; an NLP request needs at least one of keywords, niches, industries, campaign name, description or audience |
| `algorithms` | non-empty subset of `blii, greedy, celf, celf_pp, community, prefilter_celf, growth_recency` |
| `niche_filter` / `industry_filter` | must be a value from `/api/v1/niches` (`""` or `"all"` means no filter) |
| `radius` (ego) | 1–3 |
| Unknown body fields | rejected (422) |

## Endpoints

Every endpoint except `/health`, `/ready`, `/api/auth/login` and `/api/auth/register` requires a Bearer token. Campaign and job endpoints only ever touch the caller's own records: another user's id returns **404** (never 403, which would confirm that it exists).

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/health` | – | 200 HealthResponse | |
| GET | `/ready` | – | 200 ReadinessResponse | 503 |
| GET | `/api/v1/dataset/metadata` | – | 200 DatasetMetadataResponse | 401, 503 |
| GET | `/api/v1/dataset/validation` | – | 200 ValidationReportResponse | 401, 503 |
| GET | `/api/v1/graph/stats` | – | 200 GraphStatsResponse | 401, 503 |
| GET | `/api/v1/niches` | – | 200 TaxonomyResponse | 401, 503 |
| GET | `/api/v1/engine/info` | – | 200 EngineInfoResponse | 401, 503 |
| POST | `/api/auth/login` | form `username`, `password` | 200 TokenResponse | 401, 403, 422, 503 |
| POST | `/api/auth/register` | RegisterRequest | 201 RegisterResponse | 409, 422, 503 |
| GET | `/api/auth/me` | – | 200 UserResponse | 401, 503 |
| POST | `/api/auth/logout` | – | 200 LogoutResponse (token revoked) | 401, 503 |
| GET | `/api/admin/users` | – | 200 AdminUsersResponse | 401, 403, 503 |
| POST | `/api/admin/users/{username}/disable` | – | 200 AdminUserItem | 401, 403, 404, 422 (self), 503 |
| POST | `/api/admin/users/{username}/enable` | – | 200 AdminUserItem | 401, 403, 404, 503 |
| GET | `/api/v1/dashboard/summary` | – | 200 DashboardResponse | 401, 422, 503 |
| GET | `/api/v1/graph/sample` | – | 200 SampleResponse | 401, 422, 503 |
| GET | `/api/v1/graph/ego/{node_id}` | – | 200 EgoResponse | 401, 404, 422, 503 |
| GET | `/api/v1/graph/community/{community_id}` | – | 200 CommunitySubgraphResponse | 401, 404, 422, 503 |
| GET | `/api/v1/graph/neighbors/{node_id}` | – | 200 NeighborsResponse | 401, 404, 422, 503 |
| GET | `/api/v1/graph/edges/{source}/{target}` | – | 200 EdgeDetailsResponse | 401, 404, 503 |
| GET | `/api/v1/analytics/summary` | – | 200 AnalyticsSummaryResponse | 401, 503 |
| GET | `/api/v1/analytics/nodes/{node_id}` | – | 200 NodeDetailsResponse | 401, 404, 503 |
| GET | `/api/v1/analytics/rankings` | – | 200 RankingResponse | 401, 422, 503 |
| GET | `/api/v1/analytics/communities` | – | 200 CommunitiesResponse | 401, 422, 503 |
| GET | `/api/v1/analytics/communities/{community_id}` | – | 200 CommunityResponse | 401, 404, 503 |
| POST | `/api/v1/optimize` (BLII) | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/greedy` | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/celf` | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/celf-plus-plus` | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/community` | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/prefilter-celf` | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/growth-recency` | CampaignRequest | 200 OptimizationResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/graphsage-celf` | *deprecated* → prefilter-celf | | |
| POST | `/api/v1/optimize/temporal-gnn` | *deprecated* → growth-recency | | |
| POST | `/api/v1/optimize/compare` | CompareRequest | 200 CompareResponse | 401, 422, 503 |
| POST | `/api/v1/optimize/compare/jobs` | CompareRequest | 202 JobCreatedResponse | 401, 422, 503 |
| GET | `/api/v1/jobs/{job_id}` | – | 200 JobStatusResponse | 401, 404, 503 |
| DELETE | `/api/v1/jobs/{job_id}` | – | 200 JobStatusResponse (cancel requested) | 401, 404, 503 |
| GET | `/api/v1/campaigns` | – | 200 CampaignListResponse (yours only) | 401 |
| POST | `/api/v1/campaigns` | CampaignCreateRequest | 201 CampaignDetail | 401, 422 |
| GET | `/api/v1/campaigns/{id}` | – | 200 CampaignDetail | 401, 404 |
| PATCH | `/api/v1/campaigns/{id}` | CampaignUpdateRequest (any subset) | 200 CampaignDetail | 401, 404, 422 |
| DELETE | `/api/v1/campaigns/{id}` | – | 200 CampaignDeletedResponse (runs deleted, live jobs cancelled) | 401, 404 |
| POST | `/api/v1/campaigns/{id}/optimize` | `{algorithm?}` | 200 CampaignRunResponse; result becomes the portfolio | 401, 404, 422, 503 |
| POST | `/api/v1/campaigns/{id}/simulate` | `{seed_ids?, num_simulations, random_seed}` (default: the portfolio) | 200 CampaignRunResponse | 401, 404, 422 |
| POST | `/api/v1/campaigns/{id}/relevance` | – (uses saved keywords, filters, description) | 200 CampaignRunResponse | 401, 404, 422 |
| POST | `/api/v1/campaigns/{id}/compare/jobs` | `{algorithms?}` | 202 JobCreatedResponse (`run_id` saved on completion) | 401, 404, 422 |
| PUT | `/api/v1/campaigns/{id}/portfolio` | `{run_id}` or `{seed_ids}` (within budget) | 200 CampaignDetail | 401, 404, 422 |
| GET | `/api/v1/campaigns/{id}/runs?kind=` | – | 200 CampaignRunListResponse, newest first | 401, 404, 422 |
| GET | `/api/v1/campaigns/{id}/runs/{run_id}` | – | 200 CampaignRunResponse with the full stored result | 401, 404 |
| GET | `/api/v1/jobs` | – | 200 JobListResponse (yours only) | 401 |
| POST | `/api/v1/jobs/{id}/retry` | – | 202 JobCreatedResponse; idempotent; only failed or cancelled jobs | 401, 404, 422 |
| POST | `/api/v1/evaluate/monte-carlo` | MonteCarloRequest | 200 MonteCarloResponse | 401, 422, 503 |
| POST | `/api/v1/evaluate/marginal-gain` | MarginalGainRequest | 200 MarginalGainResponse | 401, 422, 503 |
| GET | `/api/v1/nlp/capabilities` | – | 200 NLPCapabilitiesResponse | 401, 503 |
| POST | `/api/v1/nlp/score-relevance` | CampaignRelevanceRequest | 200 CampaignRelevanceResponse | 401, 422, 503 |
| POST | `/api/v1/nlp/campaign-ranking` | CampaignRelevanceRequest | 200 CampaignRankingResponse | 401, 422, 503 |

The spec's "seed-set evaluation" and "spread stats" are both served by `/evaluate/monte-carlo`. It takes any seed set and returns the spread statistics: mean, SD, SE, CI, percentile interval, min/max and the cascade-size distribution. A separate endpoint would duplicate it.

## Shared contracts

**HealthResponse** (identical in `api.ts`): `{status: "ok", version, graph_loaded, uptime_s}`. `/health` is liveness only and always returns 200 while the process runs. `/ready` reports whether the graph and user store are available and whether Redis is `disabled`, `connected` or `unavailable`; it returns 503 when the graph or user store is down. Redis being unavailable never makes the service unready.

**OptimizationResponse** is returned by every optimizer:

| Field | Meaning |
|---|---|
| `algorithm` | Key (`celf`, …). `algorithm_name` is the display name. |
| `implementation_type` | Plain-language description of how it is computed (e.g. lazy-forward greedy on unified IC marginal gains) |
| `selected_influencers[]` | Selection order, `influencer_id`, cost, budget and spread before and after, `marginal_gain`, `selection_ratio`, `community_id`, reason |
| `seed_ids` | Same order as `selected_influencers` |
| `total_cost`, `remaining_budget` | `total_cost + remaining_budget = budget` |
| `expected_ic_spread` | σ(S): expected activated creators (seeds included), re-evaluated with the shared evaluation settings (1000 sims, seed 2026) |
| `spread_percentage` | `expected_ic_spread / eligible_node_count × 100` |
| `cost_per_activated_node` | `total_cost / expected_ic_spread`; `null` when no seeds are selected |
| `marginal_gain_history` | The `marginal_gain` values in selection order |
| `execution_time_ms` | Optimizer wall time (evaluation excluded) |
| `dataset_hash` | Fingerprint of the graph the result belongs to |
| `evaluation` | `{simulation_count, random_seed, eligible_node_count, …}` |

**MonteCarloResponse** uses one naming convention: `expected_spread`, `standard_deviation`, `standard_error`, `confidence_interval`, `confidence_level`, `trial_percentile_interval`, `min_spread`, `max_spread`, `activated_node_count`, `spread_percentage`, `eligible_node_count`, `simulation_count`, `random_seed`, `dataset_hash`, `probability_model`, `method`, `cached`, `cascade_distribution` and `seed_followers_total`. The Phase 5 spec listed `mean_influence_spread` and `expected_spread` and also asked for duplicates to be removed. Both meant the same number, so only `expected_spread` is kept. The aliases `confidence_interval_95`, `seeds_evaluated`, `num_simulations` and `amplification_factor` are gone too.

**Node fields** use one name per concept wherever a node appears: `influencer_id`, `cost_quote`, `community_id`, `engagement_rate`, `influence_score`. The old `id`, `cost`, `community`, `engagement` and `influence` duplicates are removed. The exception is `selected_influencers[].cost`, which is the amount the campaign pays for that seed. Edges carry `influence_probability` and `activation_probability`; `weight` is removed.

## /compare

`/optimize/compare` runs every optimizer by default, or the `algorithms` subset requested; an unknown key returns 422. All results share one evaluation (same simulation count, seed and dataset hash), and `ranking_by_expected_spread` orders them by evaluated spread. An optimizer that fails unexpectedly is reported in `failures` (`{"blii": "RuntimeError: the optimizer failed; see the server log."}`) instead of aborting the comparison; the message never contains internal details. The legacy result keys `graphsage_celf` and `temporal_gnn` are gone; the frontend adapter maps the dashboard's old keys.

## Background jobs: why and how

Comparing all seven optimizers synchronously measured about 11 s at ₹50k and about 25 s at ₹150k on the 4,500-node graph. That is long enough to hit proxy and browser timeouts and to tie up a worker. `POST /optimize/compare/jobs` returns 202 with a `job_id`; poll `GET /jobs/{id}` until the status is `completed`, `failed` or `cancelled`.

Jobs run in a small thread pool (`JOB_WORKERS`, default 2), and their state lives in the SQLite `jobs` table, so any worker can answer a poll. `DELETE` sets a cancel flag that is honoured between algorithms. Jobs left `running` when a process stops are marked `failed` at the next startup. Single-optimizer calls (1–6 s) stay synchronous. No Celery or queue service is added because the workload doesn't need one.

## Campaigns (v6.3)

A campaign stores a name, description, budget and saved settings (niche and industry filters, `max_seeds`, `active_only`, locked seeds, keywords, default algorithm). Settings are validated when saved, exactly as an optimisation request would be.

Each run is persisted with its request, a summary (seeds, cost, expected spread, confidence interval, simulation count, seed, dataset version) and the full result, so `GET .../runs/{run_id}` returns exactly what the run returned:

- `optimize` calls the same service as `/api/v1/optimize/*` and makes the result the selected portfolio.
- `simulate` calls the same service as `/evaluate/monte-carlo`, on the portfolio by default.
- `relevance` calls `/nlp/score-relevance` with the saved brief.
- `compare/jobs` queues a comparison that records its run when it finishes; a failed or cancelled job marks the run accordingly.

`PUT .../portfolio` re-selects an earlier optimisation run, or sets explicit seeds within the budget.

## Jobs (v6.3 additions)

`GET /api/v1/jobs` lists your jobs with `attempt`, `retry_of`, `campaign_id` and `duration_s`. `POST /api/v1/jobs/{id}/retry` re-runs a failed or cancelled job with its original request. A second call returns the retry already started, and completed jobs cannot be retried (422).

On startup a worker fails only the queued or running jobs whose owning process no longer exists, identified by host, pid and process start time. Jobs run by sibling workers are left alone.

## Users and persistence

Users, revoked tokens and jobs are stored in SQLite at `USER_DB_PATH`. The default is `backend/data/graphiq.db`; in Docker it is `/app/data/graphiq.db` on the `graphiq_data` volume.

- WAL mode with a 5 s busy timeout and one connection per operation, so the two uvicorn workers can share the file safely.
- Usernames and emails are unique, case-insensitive.
- Registration needs `username` (3–50), `email` (unique) and a password of 8–72 UTF-8 bytes with a letter and a digit, no surrounding whitespace, not containing the username. Over 72 bytes is a 422, never a 500 or a silent truncation.
- Passwords are stored as bcrypt hashes, cost 12.
- Tokens carry `sub`, `jti`, `iat`, `nbf`, `exp`, `iss=graphiq-api`, `aud=graphiq-dashboard`; all are required on decode. Logout revokes the token's `jti`.
- The schema is versioned with `PRAGMA user_version` (currently 3: v3 adds `campaigns`, `campaign_runs` and job ownership columns) and migrated at startup under `BEGIN IMMEDIATE`, so concurrent workers migrate once.
- No admin exists by default. One is upserted from `ADMIN_USERNAME` / `ADMIN_PASSWORD` only when both are set, or created with `scripts/manage_users.py create-admin`.
- A legacy `users.json` is imported only when `LEGACY_USERS_FILE` points at it (or via `manage_users.py import-legacy`).

## Redis

Redis is optional (`REDIS_ENABLED`). Credentials come from `REDIS_URL` or `REDIS_HOST`/`PORT`/`DB`/`USERNAME`/`PASSWORD`/`SSL`; connect and socket timeouts are `REDIS_TIMEOUT_S` (default 1 s). Keys are `[prefix:]spread:<engine>:<dataset hash>:...` with a TTL clamped to 60 s–7 days. Every cache call is wrapped: a failure is logged (the first time, then every 100th) and the request is computed without the cache, returning `cached: false`. Results never depend on Redis being up.

## Optimizer additions (v6.1)

`CampaignRequest` gained `locked_seed_ids` (required creators, see docs/OPTIMIZERS.md) and
`active_only`. Each `selected_influencers` row now also carries `locked`, `account_active`,
`pagerank` and `influence_score` (from the analytics store), so clients can show centrality
without extra calls. `details` echoes `locked_seed_ids` and `active_only`.

## Campaign relevance (v6)

See `docs/NLP.md`. Each item returns `influencer_id`, `name`, `niche`, `industry`, `account_active`, `keyword_relevance_score`, `semantic_similarity_score` (always `null`: there is no creator text), `sentiment_score` (always `null`: there is no interaction text), `final_relevance_score`, `score_breakdown`, `matched_keywords`, `unmatched_keywords`, `matched_text_terms`, `explanation` and `tie_break_value`. The response also echoes the parsed query: ignored generic terms, unmatched keywords, resolved niches and industries, and matched phrases. It reports the applied weights, the filter counts (`excluded_below_threshold`, `excluded_inactive`) and `capabilities` with the reason each unavailable capability is missing. If the vocabulary fails to load, only `/nlp/*` returns 503.

## Route audit (pre-Phase 5 → v5)

| Old route | v5 |
|---|---|
| `/health` | Same path; contract is now HealthResponse (dataset details moved to `/ready` and `/api/v1/dataset/metadata`) |
| `/api/auth/login`, `/register`, `/me` | Kept; register returns 201; `/signup` remains as a hidden alias; `/logout` added |
| `/api/v1/niches` | Now TaxonomyResponse (niches, industries, platforms, map) |
| `/api/v1/graph/sample?limit=` | `?max_nodes=` (1–400); real edges only; canonical node fields |
| `/api/v1/graph/ego/{id}` | Kept; canonical node fields; 404 for an unknown ID |
| `/api/v1/optimize*` (7) | Kept; one OptimizationResponse |
| `/api/v1/optimize/graphsage-celf`, `/temporal-gnn` | Deprecated aliases with a `deprecated_path` field |
| `/api/v1/optimize/compare` | Covers all seven optimizers, takes an `algorithms` subset, 422 for an unknown key |
| `/api/v1/evaluate/monte-carlo` | One naming convention; 10–500 simulations |
| `/api/v1/nlp/score-relevance` | v6: campaign brief → CampaignRelevanceResponse (see docs/NLP.md) |
| New | `/ready`, dataset metadata and validation, graph stats, engine info, dashboard summary, analytics (5), community subgraph, neighbors, edge details, marginal gain, campaign ranking, compare jobs |
