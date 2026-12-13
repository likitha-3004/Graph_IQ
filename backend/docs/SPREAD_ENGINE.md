# GraphIQ influence propagation engine (`graphiq_engine`, ic-engine-1.0)

`graphiq_engine.SpreadEngine` is the single source of truth for expected influence spread.
Every optimizer, the Monte Carlo evaluator, the comparison endpoint and the ego-graph view get
their spread numbers from it. `main.py` contains no other spread or simulation code.

## Definition

**σ(S) = expected number of distinct creators active when an Independent Cascade started by seed
set S stops.** Seeds are included, each creator is counted at most once, and influence moves only
along edge direction (`source → target`: the target follows the source; see `DATA_SCHEMA.md`).

`spread_percentage = expected_spread / eligible_node_count × 100`. The denominator is
`eligible_node_count`: every creator in the graph (4,500), including inactive and isolated
creators, and including the seeds.

## Effective edge probability `p_eff(u, v)`

Defined once in `graphiq_engine/probability.py` and compiled once per edge at startup:

```
p_eff(u, v) = clip( influence_probability(u, v) × overlap_factor(u, v), 0, 1 )
overlap_factor = 1                                   (default model "none")
overlap_factor = 1 − overlap_strength × audience_overlap   (opt-in model "linear")
```

`influence_probability` is the Phase 1 value, derived from interaction attributes and lying in
[0.01, 0.10]. **By default no audience-overlap discount is applied.** Redundancy between seeds is
handled by the cascade itself: a creator already activated by one seed adds nothing when another
seed reaches it. The old code multiplied every edge by (1 − 0.5·overlap), which discounted that
redundancy a second time. Also, `audience_overlap` in the synthetic dataset is derived from the
same industry, niche and platform similarity the edges are built from, so it carries no
independent evidence. The `linear` model exists for explicit experiments: it is set through
environment variables and is part of the model hash, so cached results never mix models.

Missing probabilities raise `MissingEdgeProbability` (or count as 0 with
`SPREAD_MISSING_EDGE_POLICY=zero`). Values outside [0, 1] raise an error.

## Independent Cascade

The literal algorithm (`SpreadEngine.reference_simulate`):

1. Seeds are active and form the first frontier.
2. Each newly active node tries each inactive out-neighbour once, succeeding with p_eff.
3. Newly activated nodes form the next frontier; stop when a frontier is empty.

Each node enters a frontier exactly once, so each directed edge is tried at most once, and cycles
terminate.

### Fast estimator and common random numbers

IC has the same distribution as the **live-edge model** (Kempe, Kleinberg & Tardos, 2003): flip
each edge's coin once, keep it live with probability p_eff, and the active set is everything
reachable from S over live edges. `LiveEdgeWorlds(R, seed)` samples R such worlds from
`numpy.random.default_rng(seed)`. `expected_spread` propagates all R worlds at once through a
sparse block-diagonal matrix (one SciPy sparse product per cascade step) and returns:

- the mean of |Reach_w(S)|;
- the sample standard deviation and standard error;
- the 95% confidence interval mean ± 1.96·sd/√R, clipped to [|S|, eligible nodes];
- the 2.5th–97.5th percentile of individual trials, the min and the max;
- the first 50 trial sizes.

Seed sets evaluated with the same (R, seed) see the same random scenarios. On fixed worlds the
estimate σ̂(S) is an average of reachability-coverage functions, so it is **exactly monotone and
submodular**. As a result, the marginal gain Δ(v | S) = σ̂(S ∪ {v}) − σ̂(S) is never negative,
CELF's lazy evaluation is exact, and comparisons between candidates have low variance.
`CoverageState` computes these gains incrementally: it walks from v over live edges and skips
nodes already reached by S.

Optimizers select on one set of worlds (`SPREAD_OPT_SIMULATIONS=200`, `SPREAD_OPT_SEED=101`).
The spread they report is re-estimated on independent worlds (`SPREAD_EVAL_SIMULATIONS=1000`,
`SPREAD_EVAL_SEED=2026`), so the reported number is not inflated by the selection.

## How the optimizers use the engine

All optimizers live in `graphiq_opt` and maximise this σ under the budget; see
`docs/OPTIMIZERS.md` for each algorithm, its guarantee and the validation results. They select on
the optimizer worlds and are evaluated on the independent evaluation worlds. Each audit-trail row
holds the expected spread before and after the selection, the marginal gain, gain per INR and the
running budget.

## API

| Endpoint | Purpose |
| --- | --- |
| `POST /api/v1/evaluate/monte-carlo` | `{seed_ids, num_simulations (10–500, default 500), random_seed (default 2026)}` → full evaluation |
| `POST /api/v1/evaluate/marginal-gain` | `{seed_ids, candidate_id, num_simulations, random_seed}` → σ(S), σ(S ∪ {v}), Δ |
| `GET /api/v1/engine/info` | engine version, model and hash, worlds used, cache statistics |
| all `/api/v1/optimize/*` | include `expected_spread`, `spread_percentage` and the full `spread` object (see OPTIMIZERS.md) |

Evaluation fields: `seed_ids`, `activated_node_count` (= expected_spread rounded),
`expected_spread`, `spread_percentage`, `eligible_node_count`, `standard_deviation`,
`standard_error`, `confidence_interval`, `trial_percentile_interval`, `min_spread`, `max_spread`,
`simulation_count`, `random_seed`, `dataset_hash`, `probability_model`, `method`,
`reproducibility`, `cascade_distribution`, `cached`.

Removed: `spread_multiplier` and `amplification_factor` (mean spread ÷ number of seeds had no
meaning), and the Phase 2 aliases `mean_influence_spread`, `confidence_interval_95`,
`seeds_evaluated` and `num_simulations` (Phase 5 kept one name per value; see `API.md`). The
follower sum of the seeds is reported separately as `seed_followers_total` and is never presented
as spread. Unknown seed ids return 422 instead of being dropped silently.

## Redis cache

Key: `graphiq:spread:<engine version>:<dataset fingerprint>:<model hash>:<method>:<simulations>:<random seed>:<sha256 of sorted seed ids>`.
TTL: `SPREAD_CACHE_TTL` (default 3,600 s). A new dataset or probability model changes every key,
so stale results cannot be served. Redis errors are logged and the engine continues without the
cache; correctness never depends on Redis.

## Mathematical validation (tests/test_engine.py)

- Closed forms: chain 1 + p + p² + p³, star 1 + kp, reciprocal pair, disconnected parts,
  overlapping paths 2 + 1 − (1−p)²; the exact enumeration and Monte Carlo agree within 4 standard errors.
- p = 0 never fires; p = 1 always fires, including through cycles; seeds are never counted twice.
- **Exact monotonicity and submodularity**: for a 6-node, 9-edge cyclic graph, every A ⊆ B and
  every v ∉ B is checked with exact σ (enumeration of all 2⁹ live-edge outcomes).
- On the 4,500-node graph: the common-worlds estimator is monotone and submodular in 20 random
  trials, marginal gains equal the difference of estimates and are ≥ 0, and the vectorised and
  reference estimators agree within 4 standard errors.
- Reproducibility: identical inputs give identical results; a different seed changes the trials.
- Activated sets always contain every seed and never exceed the eligible nodes.

## Benchmark (4,500 nodes, 18,009 edges, top creators by out-degree as seeds)

Measured 9 December 2026 on a 2-vCPU Linux container (Python 3.13, NumPy 2.x);
`python benchmarks/bench_spread.py` reproduces it. σ values are identical across machines, and
identical before and after the Phase 10 change, for the same seeds.

| Simulations | Seeds | World sampling (once) | Vectorised | Reference frontier | σ (95% CI) |
| --- | --- | --- | --- | --- | --- |
| 200 | 1 | 0.024 s | 0.0008 s | 0.0025 s | 6.7 (6.3–7.1) |
| 200 | 10 | | 0.0011 s | 0.012 s | 46.5 (45.4–47.6) |
| 200 | 100 | | 0.0030 s | 0.067 s | 280.5 (278.2–282.8) |
| 500 | 1 | 0.039 s | 0.0015 s | 0.0053 s | 7.0 (6.7–7.3) |
| 500 | 10 | | 0.0024 s | 0.030 s | 47.2 (46.5–47.9) |
| 500 | 100 | | 0.0071 s | 0.160 s | 280.7 (279.3–282.2) |
| 1,000 | 1 | 0.068 s | 0.0027 s | 0.010 s | 6.9 (6.6–7.1) |
| 1,000 | 10 | | 0.0042 s | 0.058 s | 47.0 (46.6–47.5) |
| 1,000 | 100 | | 0.0152 s | 0.314 s | 280.4 (279.4–281.4) |

**Phase 10 change.** `reach_counts` used to advance all R worlds at once with one sparse matrix-vector product per BFS level. That costs time in proportion to every live edge in every world, even though cascades here touch only a few nodes. It now gathers only the current frontier's out-edges from a source-indexed CSR of the block graph. The worlds are the same and the counts are identical (test: `tests/test_p10_performance.py::test_frontier_reach_counts_equal_original`). For 500 worlds and 91 seeds, the time fell from 65 ms to 3 ms, and the vectorised path is now faster than the pure-Python frontier for every seed-set size.

CELF's first pass (singleton gains for all 4,500 creators) takes 0.35 s at 200 worlds (2.3 s at 1,000). For comparison, the original implementation's first pass (`_eval_spread`, a full edge sum per candidate, not IC) re-measured at 18.8–20.6 s on this graph (the audit measured 22.7 s). Naive per-gain frontier simulation of the same IC objective takes about 1.2 s. See `FINAL_REPORT.md` (repository root), Section 13, for every before and after figure.

## Known limitations

- With p_eff in [0.01, 0.10] and about 4 edges per creator, cascades are short: σ(S) ≈ |S| plus a
  little. Maximizing σ per rupee therefore favours many low-cost creators. This follows from the
  calibration, not from the engine; raising `ProbabilityConfig.p_max` (Phase 1 config) changes it.
- PageRank in `main.py` (forward direction) is still used only by the graph sample and ego views.
