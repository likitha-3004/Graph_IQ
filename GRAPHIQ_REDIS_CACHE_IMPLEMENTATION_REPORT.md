# GraphIQ: Redis cache implementation and performance report

- **Base revision:** `a44d611` (`main`).
- **Date:** 14 December 2026.
- **Status of the changes:** in the working tree only, not committed or pushed. Pushing to `main` would redeploy the live Vercel and Render services.
- **Test environment:**
  - 2 vCPU Linux container with no GPU, Python 3.13.18 (pinned `requirements.txt`) and Node 22.
  - Redis 7, local and password-protected, `maxmemory 256mb allkeys-lru`.
  - Uvicorn with 1 worker; 2 workers for the cross-worker test.
  - The committed dataset: 4,500 nodes, 18,009 edges.

---

## 1. Initial audit (before any code change)

| Question | Finding (from the code at `a44d611`) |
|---|---|
| Redis configured? | Yes. `utils/cache.py::connect_redis` creates one synchronous `redis.Redis` client per worker at startup (redis-py 5.2.0, already pinned). It is optional (`REDIS_ENABLED`), uses bounded timeouts, and never logs credentials. |
| Connection reuse | One client per process; redis-py pools connections inside the client. No per-request connections. |
| Existing cache code | `graphiq_engine/cache.py::SpreadCache`: the Monte Carlo spread cache, with JSON values and a TTL clamped to 60 s–7 days. |
| Existing keys | `graphiq:spread:<engine>:<dataset fingerprint>:<probability-model hash>:<method>:<simulations>:<seed>:<sha256 of sorted seed ids>` |
| Endpoints using Redis | `/evaluate/monte-carlo`, `/evaluate/marginal-gain`, campaign simulate, and the evaluation step of every optimizer (all through `SpreadEngine.expected_spread`). |
| Redis accessed at runtime? | Yes, verified. A repeated Monte Carlo request dropped from 85.4 ms to 3.6 ms with Redis on (baseline below). |
| Invalidation | Implicit only: keys are versioned, so a new dataset or model changes every key. There was no explicit invalidation. |
| Celery / other Redis users | None. Celery is not in the code or `requirements.txt`. Background jobs use a thread pool with SQLite. |
| Neo4j | Not present. It was removed in Phase 8 (see `docs/DEPLOYMENT.md`). Nothing to cache. |
| Graph loading and analytics | The graph is built once per worker and held in memory. PageRank, betweenness, closeness, degree and Louvain are computed once and persisted by the versioned disk metrics cache (`graphiq_analytics/metrics_cache.py`), keyed by dataset fingerprint, analytics config, engine version and probability model. Endpoints read from memory in 2–11 ms. |
| Not cached | **Optimizer results.** Every identical `/optimize*` or `/optimize/compare` request recomputed the portfolio: CELF ~350 ms, CELF++ ~970 ms, greedy ~7.5 s, full comparison ~8.3 s (baseline below). These results are deterministic functions of their inputs, so this was the real bottleneck. |
| Defect found | `SpreadCache.get` counted an undecodable Redis entry as a **hit** (the hit counter rose before decoding), although nothing was served. Fixed: it is now a serialization error plus a miss. |

**Decision.** Add a Redis result cache for optimizer and comparison results, which is the measured bottleneck. Keep the analytics in their existing in-memory and versioned disk cache: they already answer in milliseconds, and copying a 4,500-node metrics payload into Redis per request would be slower than reading memory. Keep and harden the existing spread cache.

## 2. Files changed

**New**

| File | Purpose |
|---|---|
| `backend/services/result_cache.py` | Central `ResultCache`: versioned keys, JSON envelope (NumPy-safe), get/set/delete, pattern invalidation (SCAN + UNLINK), single flight (in-process lock plus Redis lock with owner token), error categories, statistics. |
| `backend/services/cache_service.py` | Health, statistics and invalidation logic for the endpoints. |
| `backend/routes/cache.py` | `GET /api/v1/cache/stats`, `GET /api/v1/cache/health`. |
| `backend/tests/test_result_cache.py` | 28 tests: key design, hit/miss/bypass, expiry, Redis failure, corrupt entries, NaN, single flight, lock-owner crash, wait timeout, invalidation scope, API integration. |

**Modified**

| File | Change |
|---|---|
| `backend/services/optimization_service.py` | `run()` validates as before, then serves from `ResultCache.get_or_compute`. The former body is now `_compute()`, unchanged. Adds `cache_key()` and `CODE_HASH`. |
| `backend/graphiq_engine/cache.py` | Corrupt entry is no longer counted as a hit. Adds latency, hit ratio, bypass and serialization-error counters. Logs only the exception type. |
| `backend/graphiq_engine/engine.py` | `expected_spread(use_cache=False)` now counts a bypass and refreshes the entry. The estimator is unchanged. |
| `backend/models/requests.py` | Optional `use_cache: bool = True` on optimizer, compare, Monte Carlo and marginal-gain requests. New `CacheInvalidateRequest`. |
| `backend/models/responses.py` | `OptimizationResponse.cached: bool = False`. Cache health, stats and invalidate response models. |
| `backend/routes/admin.py` | `POST /api/admin/cache/invalidate` (admin only). |
| `backend/routes/evaluation.py`, `backend/services/propagation_service.py` | Pass `use_cache` through. |
| `backend/services/bootstrap.py`, `backend/state.py` | Create `ResultCache` on the shared Redis client at startup. |
| `backend/config.py` | `OPTIMIZER_CACHE_TTL`, `CACHE_LOCK_TTL_S`, `CACHE_LOCK_WAIT_S`, with validation. |
| `backend/main.py` | Registers the cache router. |
| `backend/openapi.json` | Regenerated: 53 → 56 paths, 57 → 60 operations. Additions only. |
| `b2b-influencer-dashboard/app/lib/api-schema.ts`, `api-schemas.json` | Regenerated from the new OpenAPI by the project's `scripts/sync-api.mjs`. Additions only. No UI change. |
| `backend/tests/test_p9_api.py`, `backend/tests/conftest.py` | The route-inventory test lists the 3 new routes; the new test file is in the "Performance" report category. |
| `backend/.env.example`, `backend/docs/DEPLOYMENT.md` | Documents the new settings and the caching model. |

**Unchanged:**
- Optimizer algorithms (`graphiq_opt/`), PageRank, Louvain, centrality (`graphiq_analytics/`).
- The IC model and Monte Carlo estimator.
- Datasets, the SQLite schema, authentication logic.
- `docker-compose.yml`, both Dockerfiles, `requirements.txt`, `package.json` and lockfiles.
- All frontend components.

## 3. Caching architecture

```
request ─► validation (filters, locked seeds, budget)  ← always runs; invalid input fails as before
        ─► ResultCache.get_or_compute(key, compute)
              ├─ use_cache=false ─────────────► compute, store, cached:false   ("bypass")
              ├─ Redis disabled ──────────────► compute                         ("disabled")
              ├─ GET key ─ hit ───────────────► return stored result, cached:true
              │          └ error (conn/decode) ► compute, try to store         ("error", never a hit)
              └─ miss ─► per-key thread lock (this worker)
                        └─► Redis lock SET key:lock <token> NX PX <CACHE_LOCK_TTL_S>
                              ├─ acquired ─► re-check, compute, SETEX key, release lock by compare-and-delete
                              └─ held ─────► poll for the result; take over if the lock vanishes (owner failed or expired);
                                             compute after CACHE_LOCK_WAIT_S rather than wait indefinitely
```

- **Comparison.** `/optimize/compare` and comparison jobs call `run()` once per algorithm, so each algorithm's result is cached and reused by later comparisons and single-algorithm requests. The comparison's own `execution_time_ms` stays the real wall time of the call.
- **Synchronous client.** The cache uses the synchronous redis-py client, not `redis.asyncio`. The cached work runs in FastAPI's thread pool (synchronous endpoints and the job runner) and the computations are CPU-bound. An async client would need a bridge between the event loop and the threads, and would add no throughput. The client already pools its connections, and no new dependency was added.

## 4. Cache-key design

| Cache | Key |
|---|---|
| Optimizer / comparison (new) | `graphiq:v1:optimizer:<dataset fingerprint>:<probability-model hash>:<engine version>:<code hash>:<algorithm>:<sha256(inputs)[:32]>` |
| Monte Carlo spread (existing) | `graphiq:spread:<engine version>:<dataset fingerprint>:<model hash>:<method>:<simulations>:<random seed>:<sha256(sorted seed ids)[:32]>` |

- **Hashed inputs (optimizer):** the full request except `use_cache`, covering budget, niche and industry filters, `max_seeds`, `candidate_fraction`, community options, locked seeds and `active_only`. Also the algorithm options, the optimizer worlds (200 simulations, seed 101), the evaluation worlds (1,000 simulations, seed 2026), the analytics state digest and the metrics key. The digest is included because PageRank and influence score appear in each row.
- **Canonicalisation:** the JSON is canonical (sorted keys, no whitespace), so field order does not change the key.
- **Code hash:** SHA-256 of `graphiq_opt/*.py`, `graphiq_engine/*.py`, `graphiq_analytics/*.py`, `services/optimization_service.py` and `models/responses.py`. Any change to them selects a new namespace.
- **Length:** a measured key is 167 characters, for example `graphiq:v1:optimizer:8695079e…02e02d:bb889bf58ca61d08:ic-engine-1.0:63d4cb589860:celf:a1030dc7…`.
- **Prefix:** `REDIS_KEY_PREFIX` (default `graphiq`) replaces `graphiq` when several deployments share one Redis.
- **Tenancy:** results contain no user data. They depend only on the request and the global dataset, so they are safely shared between users. This was verified: stored values contain no usernames or tokens, and a second user received the identical cached result. Campaign runs are still stored per user in SQLite.
- **Selected ids are never the whole key.** Budget, algorithm, dataset, probabilities and every other input are part of it.

## 5. Invalidation

| Change | Mechanism | Verified |
|---|---|---|
| Dataset files (nodes, edges, probabilities) | New fingerprint on restart → new namespace for optimizer, spread and metrics caches | Key-component unit tests; same mechanism as the metrics cache |
| Probability-model configuration | New model hash → new namespace | Restarted with `SPREAD_OVERLAP_ADJUSTMENT=linear`: miss, different result (σ 52.717 → 51.769), old and new namespaces side by side |
| Optimizer/evaluation worlds, analytics config | Part of the hashed inputs or metrics key | Unit tests |
| Optimizer or engine code | Code hash → new namespace | By construction |
| Request inputs (budget, filters, locked seeds, options) | Part of the hashed inputs | API checks: every variant was a miss |
| Manual | `POST /api/admin/cache/invalidate {"scope": "optimizer" \| "spread" \| "all"}`: SCAN + UNLINK on GraphIQ keys only, never FLUSHDB, locks skipped | Admin-only (403 otherwise); deleted GraphIQ keys; an unrelated key survived |

Old namespaces are not deleted eagerly; they expire by TTL. Redis `maxmemory` with LRU, as set in `docker-compose.yml`, bounds memory meanwhile.

## 6. TTL configuration

| Setting | Default | Range | Applies to |
|---|---|---|---|
| `OPTIMIZER_CACHE_TTL` | 900 s | 60–604,800 | Optimizer and comparison results (new) |
| `SPREAD_CACHE_TTL` | 3,600 s | 60–604,800 | Monte Carlo spreads (existing, unchanged) |
| `CACHE_LOCK_TTL_S` | 300 s | 5–3,600 | Single-flight lock lifetime; a crashed owner's lock expires |
| `CACHE_LOCK_WAIT_S` | 120 s | 0–3,600 | Longest wait for another worker's result before computing |
| Graph metrics | until the dataset or config changes | n/a | Versioned disk cache (existing) |

Because keys are versioned, the TTLs only bound memory. A longer optimizer TTL is safe if memory allows. Verified: a stored entry had TTL 895 s a few seconds after writing.

## 7. API endpoints affected

- **New:**
  - `GET /api/v1/cache/stats` (signed in)
  - `GET /api/v1/cache/health` (signed in)
  - `POST /api/admin/cache/invalidate` (admin)
- **Faster, contract unchanged except optional additions:**
  - `/api/v1/optimize`, `/optimize/greedy`, `/celf`, `/celf-plus-plus`, `/community`, `/prefilter-celf`, `/growth-recency`
  - the deprecated aliases `/graphsage-celf` and `/temporal-gnn`. They share the entry of the algorithm they run and keep their `deprecated_path`.
  - `/optimize/compare`, `/optimize/compare/jobs`, `/campaigns/{id}/optimize`, `/campaigns/{id}/compare`
- **Optional request field `use_cache` (default `true`):** every request above, plus `/evaluate/monte-carlo` and `/evaluate/marginal-gain`. Requests that omit it behave as before.
- **Optional response field:** `OptimizationResponse.cached`. `MonteCarloResponse.cached` already existed. When `cached` is `true`, `execution_time_ms` and `evaluation.evaluation_time_ms` describe the original computation.

## 8. Environment variables

The new variables are `OPTIMIZER_CACHE_TTL`, `CACHE_LOCK_TTL_S` and `CACHE_LOCK_WAIT_S`. All are optional, with defaults above, and documented in `.env.example` and `docs/DEPLOYMENT.md`. No existing variable changed.

## 9. Benchmarks (measured, not estimated)

- **Method:** `bench.py` sends each request once ("first"), then three more identical times, and reports the median of those ("repeat"). Timings are client-side wall clock over HTTP on localhost.
- **"Before":** commit `a44d611`, unchanged.
- **"After":** this change.
- **Conditions:** same container, dataset, Redis, 1 worker and inputs. Redis was flushed and the database fresh before each run.

| Operation | Before: first | Before: repeat | After: first | After: repeat (cached) | Repeat improvement |
|---|---:|---:|---:|---:|---:|
| Graph loading, cold start (no metrics cache) | 13.43 s | n/a | 13.32 s | n/a | n/a |
| Graph loading, warm start (existing metrics cache) | n/a | n/a | n/a | 1.99 / 2.09 / 2.19 s | 84% vs cold (existing mechanism, unchanged) |
| PageRank ranking (`/analytics/rankings`) | 11.2 ms | 7.0 ms | 9.9 ms | 5.8 ms | none attributable: in-memory, unchanged code, within run-to-run noise |
| Community detection (`/analytics/communities`) | 8.2 ms | 7.0 ms | 6.5 ms | 5.9 ms | none attributable (as above) |
| Influence propagation (`/evaluate/marginal-gain`, 500 sims) | 8.4 ms | 3.1 ms | 8.2 ms | 3.2 ms | already cached before; unchanged |
| Monte Carlo (91 seeds, 500 sims) | 85.4 ms | 3.6 ms | 79.9 ms | 3.5 ms | already cached before; unchanged |
| Budget optimization: CELF, ₹50,000 | 554.1 ms | 347.5 ms | 482.3 ms | 5.4 ms | **98.4%** |
| Budget optimization: BLII, ₹50,000 | 562.9 ms | 339.4 ms | 492.1 ms | 5.3 ms | **98.4%** |
| Budget optimization: CELF++, ₹50,000 | 932.3 ms | 971.0 ms | 959.7 ms | 5.0 ms | **99.5%** |
| Budget optimization: community, ₹50,000 | 719.8 ms | 764.0 ms | 720.5 ms | 5.2 ms | **99.3%** |
| Budget optimization: greedy, ₹50,000 | 7,130.3 ms | 7,555.2 ms | 7,054.2 ms | 5.3 ms | **99.9%** |
| Algorithm comparison (7 algorithms, ₹40,000) | 8,562.4 ms | 8,328.0 ms | 7,872.8 ms | 14.8 ms | **99.8%** |

- **Improvement formula:** (before repeat − after repeat) / before repeat × 100. It compares the same repeated request with and without the new cache.
- **First requests:** they cost the same before and after (within noise), because the first call still computes.
- **Analytics rows:** these endpoints were not changed; their small differences are run-to-run variation, not an improvement.

**Other measured figures**

| Scenario | Result |
|---|---|
| Redis down (CELF, ₹25,000) | 306 ms, computed, `cached: false`, identical to the result computed with Redis up |
| Single flight, 1 worker, 4 identical uncached greedy requests | 1 computation (stores +1); 3 of 4 served the stored result; 3.55 s wall in total, about one greedy run |
| Single flight, 2 workers, 6 identical uncached greedy requests | Logged computations = 1; 5 of 6 served from cache; 4.40 s wall; no lock keys left |
| Redis round-trip latency (cache stats, verification run) | p50 0.147 ms, p95 0.294 ms, max 5.75 ms |
| Hit ratio (verification run, 112 optimizer lookups, mostly intentional misses) | 0.657; spread cache 0.571 |
| Computation time saved by hits (same run) | 91.9 s saved vs 43.1 s computed |

## 10. Cache correctness results

**Summary:**
- Live-server checks: main 57/57 (2 filter checks corrected and rerun, see below), Redis down 6/6, model change 3/3, 2 workers 2/2.
- Unit and integration tests: 28/28.
- Full backend suite: **623 passed, 0 failed** (595 existing + 28 new).
- Frontend: `tsc` 0 errors, Vitest 115/115, ESLint 0 errors (the 1 existing warning), production build OK.
- E2E in Chrome against the new backend: journey 17/17, walkthrough 15/15, pages 10/10, a11y 21/21.

| Requirement | Evidence | Result |
|---|---|---|
| Identical inputs return valid cached results | All 7 algorithms: repeat `cached: true`, every field except timings equal to the first response | PASS |
| Cached output equals a fresh computation | All 7 algorithms: `use_cache: false` result equals the cached one; Monte Carlo equal to the last digit | PASS |
| Different budgets → different entries | 30,000 vs 30,001; 15,000 vs 15,001 | PASS |
| Different algorithms → different entries | Greedy vs CELF at the same budget | PASS |
| Different parameters → different entries | `max_seeds`, locked seed, `active_only`, `candidate_fraction` (16 vs 24 seeds), niche "Application Security", industry "Artificial Intelligence & Data" | PASS* |
| Different datasets/models never share results | Model-change restart: miss, different σ; key-component unit tests | PASS |
| Fresh simulations can bypass the cache | `use_cache: false` on optimizer and Monte Carlo: `cached: false`, recomputed | PASS |
| Stochastic semantics explicit | Same `random_seed` → same live-edge worlds → identical numbers, cached or not. A new `random_seed`, seed set or simulation count is always a new computation (verified). Independent experiments use a new seed. | PASS |
| Redis failure gives correct responses | 200, `cached: false`, values equal to the reference; health `unavailable`; recovered automatically when Redis returned | PASS |
| Errors are never hits | Corrupt entry → serialization error, recomputed, hits unchanged, entry overwritten; connection errors counted separately | PASS |
| Serialization preserves values and types | int stays int and float stays float through Redis; NumPy scalars and arrays converted; NaN refused (not stored) | PASS |
| Concurrent requests do not corrupt values | Single flight in 1 and 2 workers: one computation, all responses identical | PASS |
| Failed computation leaves no lock | Unit test: exception releases the lock; a crashed owner's lock is taken over after expiry; waiters time out to computing | PASS |
| Invalid input still rejected | Unknown locked seed and negative budget → 422 | PASS |

\* The first run of the two filter checks used filter values that do not exist in the dataset; the API correctly answered 422. They were rerun with real values from `/api/v1/niches` and passed.

## 11. Final implementation checklist

**Redis infrastructure**
- [x] Redis connection verified: `/ready` and `/api/v1/cache/health` report `connected`; ping 0.1–0.3 ms.
- [x] Connection pooling implemented: one redis-py client per worker with its internal pool, shared by both caches.
- [x] Redis health check verified: `/api/v1/cache/health` shows `connected`, then `unavailable` with Redis stopped, then `connected` after restart.
- [x] Redis failure handling verified: 6/6 checks with Redis stopped; unit tests.

**Caching implementation**
- [x] Graph preprocessing cached: existing in-memory graph plus versioned disk metrics cache, not Redis (deliberate). Cold 13.3 s → warm ~2.1 s.
- [x] PageRank cached: same versioned metrics cache; endpoints serve from memory in 6–11 ms.
- [x] Community detection cached: same mechanism.
- [x] Centrality results cached: same mechanism (degree, betweenness, closeness).
- [x] Influence propagation cached: existing Redis spread cache (marginal gain and evaluation); corrupt-entry bug fixed; bypass added.
- [x] Budget optimizer cached: new; 98.4–99.9% faster on repeat.
- [x] Monte Carlo cached: existing Redis spread cache; bypass added.
- [x] Algorithm comparison cached: per algorithm; 8.3 s → 14.8 ms on repeat.

**Correctness**
- [x] Cache keys include all relevant inputs (section 4; every variant tested was a miss).
- [x] Dataset versioning implemented: fingerprint, model hash, engine version and code hash in every key.
- [x] Cache invalidation verified: automatic namespaces plus the admin endpoint.
- [x] TTL configuration verified: env-configurable and validated; observed TTL 895 s ≤ 900.
- [x] Cache bypass works: `use_cache: false`.
- [x] Concurrent request handling verified: 1 and 2 workers.
- [x] Stale results are not returned: model change, input changes and corrupt entries all verified.

**Performance**
- [x] Before-and-after benchmarks recorded (section 9).
- [x] Cache hit ratio measured: 0.657 optimizer / 0.571 spread in the verification run.
- [x] Response latency measured: per endpoint, first and repeat.
- [x] Processing time improvement calculated: 98.4–99.9% on repeated optimizer and comparison requests.

**Integration**
- [x] Existing API contracts preserved: additive optional fields and 3 new endpoints; regenerated OpenAPI; contract and route tests pass.
- [x] Existing frontend functionality preserved: no UI change; 63/63 E2E steps; Vitest 115/115.
- [x] Existing graph algorithms preserved: no change in `graphiq_opt/` or `graphiq_analytics/`; the engine's estimator is untouched; cached results equal fresh ones.
- [x] Existing database configuration preserved: SQLite unchanged.
- [x] Existing deployment configuration preserved: `docker-compose.yml`, Dockerfiles and `requirements.txt` unchanged; new files are covered by the Dockerfile's existing `COPY` lines.

## 12. Limitations and recommendations

1. **The live deployment gets no benefit yet.** The Render backend runs with `REDIS_ENABLED=false` (Free plan, no Redis). To benefit there, add a Redis instance (for example Render Key Value) and set `REDIS_URL` with `REDIS_ENABLED=true`. Without Redis everything works exactly as before.
2. **Counters are per worker** and reset on restart; `/api/v1/cache/stats` reports the worker that answered. For fleet-wide metrics, export them to a metrics system.
3. **`execution_time_ms` on a cached response is the original computation time** (flagged by `cached: true`). The UI shows that number and has no "cached" badge yet; adding one is a small, optional frontend change.
4. **A cache hit still takes an optimizer slot** (`MAX_CONCURRENT_OPTIMIZATIONS`) because the slot is acquired in the route before `run()`. Hits are fast, so this matters only under saturation. Moving the cache check ahead of the slot would remove it.
5. **Dataset changes need a restart** (unchanged behaviour): the graph is loaded at startup, and the new fingerprint then switches every namespace.
6. **Old namespaces linger until their TTL** after a dataset, model or code change. Use `POST /api/admin/cache/invalidate` to clear them at once.
7. **Benchmark scope:** one container, local Redis (sub-millisecond latency), 1 worker, medians of 3 repeats. A networked Redis adds its round-trip time to each hit, which would still be far below the computation it replaces.
8. **Defect fixed along the way:** `SpreadCache` had counted unreadable entries as hits (section 1).
