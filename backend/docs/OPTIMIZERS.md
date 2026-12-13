# GraphIQ optimization engine (`graphiq_opt`)

**Problem.** Choose a portfolio S of eligible creators to maximise σ(S), the expected number of
distinct creators activated under the Independent Cascade model (seeds included), subject to
Σ cost(v) ≤ B, optionally with |S| ≤ k. Every optimizer uses the same objective: the unified
engine's σ̂ on fixed optimizer worlds (`graphiq_engine.CoverageState`, 200 worlds, seed 101).
Reported spreads are re-estimated on 1,000 independent evaluation worlds (seed 2026). None of the
optimizers has its own spread formula.

**Eligible creator.** `account_active` is true; `cost_quote` is finite and > 0; cost ≤ budget;
the creator passes the niche and industry filters (case-insensitive substring; empty or "all"
means no filter).

**Units.** Spread and marginal gain are in expected activated creators. Cost and budget are in INR
(`cost_quote`, never rescaled). The selection ratio is marginal gain per INR.

## Algorithms and guarantees

| Key | Name | What it does | Class | Guarantee (relative to the optimum of σ̂) |
| --- | --- | --- | --- | --- |
| `greedy` | Greedy (budgeted best-of) | Plain greedy re-evaluating every candidate each step; runs cost-benefit (gain/cost) and unit-cost (gain) variants, plus the best affordable singleton; keeps the best | approximation | ½(1 − 1/e) ≈ 0.316 for the budgeted problem (Khuller, Moss & Naor 1999; Leskovec et al. 2007); (1 − 1/e) ≈ 0.632 for unit-cost greedy under a cardinality constraint (Nemhauser, Wolsey & Fisher 1978) |
| `celf` | CELF | The same best-of procedure with lazy evaluation: priority queue of cached upper bounds, re-evaluates only the top until it is fresh | approximation | Same as greedy: identical selections, because lazy evaluation is exact for a submodular objective |
| `celf_pp` | CELF++ | CELF plus the previous-best cache of Goyal, Lu & Lakshmanan (2011): each candidate keeps mg1, prev_best, mg2 = Δ(u \| S + prev_best) and flag. If prev_best becomes the next seed, mg1 = mg2 without simulation. Budget-aware: ranked by gain per INR (cost-benefit) or gain (unit cost) | approximation | Same as greedy (identical selections) |
| `blii` | BLII | Cost-benefit greedy on unified marginal gains. After each pick, recomputes only the candidates whose live-edge reach touches newly covered nodes (an exact local update); every other gain is still exact | heuristic | None: cost-benefit greedy alone can be arbitrarily bad (see the singleton example in the tests) |
| `community` | Community-aware optimizer | Deterministic Louvain communities from `graphiq_analytics` (the same partition the dashboard shows) → feasible proportional budget allocation (by size or by influence) → CELF inside each community on one shared global coverage state → optional leftover reallocation → global IC evaluation; optional caps on seeds and budget share per community | heuristic | None |
| `prefilter_celf` | Heuristic Pre-filter + CELF | Replaces "GraphSAGE + CELF++" (no trained model exists). Score = 0.40·one-hop reach (Σ p_eff out) + 0.30·reverse PageRank + 0.15·log followers + 0.15·engagement, each min-max normalised over eligible creators. Keeps the top `candidate_fraction` (default 30%, at least 10), then best-of CELF | heuristic | None overall; the CELF bound holds only within the shortlist |
| `growth_recency` | Growth and Recency Heuristic | Replaces "Temporal GNN-LSTM" (the data has no time-stamped snapshots, so no temporal model can be trained or validated). Score = 0.40·growth % (negatives kept) + 0.30·outgoing recency (mean exp(−days/30) over out-edges) + 0.30·one-hop reach; fills the budget by score per INR | heuristic | None; it does not predict future influence |

The guarantees hold exactly for σ̂ on the optimizer worlds, because σ̂ is monotone and submodular
there. With respect to the true σ they hold up to Monte Carlo sampling error (Kempe, Kleinberg &
Tardos 2003).

### Why there is no GraphSAGE or temporal model

The project has no trained GraphSAGE model, no PyTorch or PyTorch Geometric, and no labels for
supervised training. The edge data has one `last_interaction` value per edge and no time-stamped
snapshots, so no held-out future period exists to validate a temporal model. Both methods are
therefore implemented as documented heuristics, as the specification's option B requires. Adding
real models would need simulated-spread labels with a leakage-free split (GraphSAGE) and
snapshot data (temporal).

## Community allocation

B_k = B · w_k / Σ w over communities with at least one eligible member, where w_k is the
community's size, or the sum of its eligible members' singleton gains (`allocation=influence`).
A community whose share is below its cheapest eligible member's cost gets 0, and its share is
redistributed; this repeats until every funded community is feasible. Budgets are never raised to
a member's cost (the old defect). `max_budget_share_per_community` caps any community's share, and
`max_seeds_per_community` caps its seed count. Unspent budget can be reallocated across
communities with the caps still applied. Because every community shares one coverage state,
creators reached from two communities are counted once. The final portfolio is evaluated as a
whole by the global engine; community spreads are never added together.

## Audit trail

Each selected creator gets one row:

- `selection_order`, `influencer_id`, `cost`
- `remaining_budget_before`, `remaining_budget_after`
- `expected_spread_before`, `expected_spread_after` (optimizer worlds)
- `marginal_gain` (= after − before) and `selection_ratio` (= gain / cost)
- `community` and `selection_reason`

Legacy keys (`node_id`, `expected_influence`, `marginal_efficiency`, `remaining_budget`) carry the
same values for the current frontend.

## API

| Endpoint | Optimizer |
| --- | --- |
| `POST /api/v1/optimize` | BLII |
| `POST /api/v1/optimize/greedy` | Greedy |
| `POST /api/v1/optimize/celf` | CELF |
| `POST /api/v1/optimize/celf-plus-plus` | CELF++ |
| `POST /api/v1/optimize/community` | Community-aware |
| `POST /api/v1/optimize/prefilter-celf` | Heuristic pre-filter + CELF |
| `POST /api/v1/optimize/growth-recency` | Growth and recency heuristic |
| `POST /api/v1/optimize/compare` | All of them (or `algorithms: [...]`) with one methodology |
| `/optimize/graphsage-celf`, `/optimize/temporal-gnn` | Deprecated aliases that run the renamed methods |

Request fields: `budget`, `niche_filter`, `industry_filter`, `max_seeds`, `candidate_fraction`,
`community_allocation`, `max_seeds_per_community`, `max_budget_share_per_community`,
`reallocate_leftover`, `locked_seed_ids`, `active_only`.

**Locked seeds (Phase 7).** `locked_seed_ids` (up to 50) are creators every portfolio must contain.
Each optimizer's state starts with them, in the order given: they are paid from the budget, count
towards `max_seeds` and the community caps, are excluded from the candidate pool, and appear first
in `selected_influencers` with `locked: true` and the reason "locked by the user". The request is
rejected (422) if a locked ID is unknown, inactive (unless `active_only` is false), has no valid
cost, if their total cost exceeds the budget, or if there are more of them than `max_seeds`.
The approximation guarantees then apply to the remaining selection given the locked set.

**Eligibility.** `active_only` (default true) excludes inactive accounts; false makes them eligible.

Every result returns:

- the algorithm, its implementation type, classification and approximation guarantee;
- the selected creators, seed count, total cost and remaining budget;
- `expected_spread` with its 95% CI, and `spread_percentage`;
- `cost_per_activated_node`, `execution_time_s`, `gain_evaluations`;
- `marginal_gain_history`, the audit trail and algorithm details.

`total_estimated_audience_reach` now equals `expected_spread`. The follower sum is reported
separately as `seed_followers_total` and is never presented as spread.

## Validation

`tests/test_optimizers.py` and `benchmarks/validate_optimizers.py` check the following.

- **Exhaustive optimum** on a 9-creator fixture with overlapping audiences, unequal costs and one
  inactive creator, for budgets 100–2,000. No algorithm exceeds the optimum of its own objective,
  and every approximation algorithm reaches at least ½(1 − 1/e) of the exact-σ optimum.

| Budget | Exact optimum | Greedy / CELF / CELF++ | BLII | Community | Pre-filter + CELF | Growth & recency |
| --- | --- | --- | --- | --- | --- | --- |
| 350 | 3.820 | 3.820 (0.0%) | 3.820 (0.0%) | 3.000 (21.5%) | 3.820 (0.0%) | 3.820 (0.0%) |
| 600 | 5.820 | 5.820 (0.0%) | 5.820 (0.0%) | 4.000 (31.3%) | 5.820 (0.0%) | 5.820 (0.0%) |
| 900 | 7.376 | 6.820 (7.5%) | 6.820 (7.5%) | 6.820 (7.5%) | 6.820 (7.5%) | 6.820 (7.5%) |
| 1,200 | 7.860 | 7.820 (0.5%) | 7.820 (0.5%) | 6.900 (12.2%) | 7.820 (0.5%) | 7.820 (0.5%) |
| 2,000 | 8.876 | 8.876 (0.0%) | 7.900 (11.0%) | 7.900 (11.0%) | 8.876 (0.0%) | 8.800 (0.9%) |

At budget 2,000, BLII (cost-benefit only) misses the expensive hub that the best-of rule keeps.
This is the failure that the best-singleton correction exists to prevent.

- **Equivalence**: CELF and CELF++ select exactly the plain-greedy portfolio, and BLII exactly
  the plain cost-benefit greedy portfolio, on the fixture and on the full graph.
- **Edge cases**: no feasible candidate, a single feasible candidate, inactive creators never
  selected, empty and unknown filters, industry filter, disconnected communities, community
  allocation and diversity caps, and different shortlist sizes.
- **Acceptance criteria**: budget never exceeded, every seed eligible with a valid cost, audit rows
  consistent (running budget, spread before/after, gain ≥ 0, ratio = gain/cost), reproducible
  results, one evaluation methodology in `/compare`, and no GraphSAGE/GNN/LSTM labels in any result.

## Performance on the 4,500-creator dataset (₹50,000, cloud workspace)

| Algorithm | Seeds | σ (95% CI) | INR per activated creator | Time | Gain evaluations |
| --- | --- | --- | --- | --- | --- |
| BLII | 91 | 97.14 (96.89–97.39) | 512 | 0.36 s | 5,677 |
| CELF | 91 | 97.14 (96.89–97.39) | 512 | 0.31 s | 12,722 |
| CELF++ | 91 | 97.14 (96.89–97.39) | 512 | 2.03 s | 21,141 |
| Greedy | 91 | 97.14 (96.89–97.39) | 512 | 7.21 s | 336,909 |
| Community-aware | 90 | 95.91 (95.66–96.15) | 519 | 0.81 s | 40,654 |
| Growth & recency | 76 | 85.37 (85.07–85.68) | 586 | 0.01 s | — |
| Pre-filter + CELF | 20 | 30.58 (30.27–30.89) | 1,591 | 0.23 s | 3,809 |

CELF needs 26× fewer gain evaluations than plain greedy. CELF++ is slower than CELF on this graph:
cascades are short, so its extra Δ(u | S + prev_best) evaluation in the first pass costs more than
the re-evaluations it saves. That matches independent benchmarks that found CELF++ often no faster
than CELF (Arora, Galhotra & Ranu, SIGMOD 2017). The pre-filter's top-30% shortlist favours large,
expensive creators, so it buys far fewer seeds. Results at ₹10,000 and ₹150,000 are in
`benchmarks/validate_optimizers.py` output.

## Runtime (Phase 10, 4,500 nodes, ₹50,000, 200 optimizer worlds)

| Optimizer | Before | After | Portfolio |
|---|---:|---:|---|
| BLII | 0.39 s | 0.34 s | identical |
| CELF | 0.34 s | 0.34 s | identical |
| CELF++ | 2.12 s | 0.95 s | identical (21,141 gain evaluations both times) |
| Community | 0.70 s | 0.69 s | identical |
| Pre-filter + CELF | 0.21 s | 0.22 s | identical |
| Growth / recency | 0.01 s | 0.01 s | identical |
| Greedy (reference, not lazy) | 7.31 s | 7.26 s | identical |

CELF++ was slower than CELF because each `gain_given(v, prev_best)` recomputed `prev_best`'s reach in every world. That reach is now cached until `prev_best` or the committed seeds change (exactly equivalent; `tests/test_p10_performance.py::test_cached_gain_given_equals_fresh_computation`). CELF++ still makes more gain evaluations than CELF here, because its extra bookkeeping pays off only when a single evaluation is far more expensive than these live-edge counts. That is a property of the method, and it is reported rather than hidden. Plain greedy is kept as the unoptimised reference that CELF and CELF++ must match.

