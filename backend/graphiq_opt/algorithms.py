"""
GraphIQ influencer optimizers.

Problem:  maximise sigma(S)  subject to  sum_{v in S} cost(v) <= B
(optionally also |S| <= k), over eligible creators.

Every optimizer below uses ONE objective: the unified IC engine's sigma_hat
on fixed optimizer worlds (graphiq_engine.CoverageState). On fixed worlds
sigma_hat is monotone and submodular (an average of reachability coverage
functions), which is what the guarantees below rely on. With respect to the
true sigma they hold up to Monte Carlo sampling error.

Guarantees (Nemhauser, Wolsey & Fisher 1978; Khuller, Moss & Naor 1999;
Leskovec et al. 2007):
  * cardinality greedy (unit costs, |S| <= k):   >= (1 - 1/e) * OPT
  * budgeted "best-of" greedy = max(cost-benefit greedy, unit-cost greedy,
    best affordable singleton):                  >= (1/2)(1 - 1/e) * OPT
  * cost-benefit greedy alone (incl. BLII):      no constant-factor guarantee
  * CELF / CELF++: identical selections to the corresponding plain greedy
    (lazy evaluation is exact for submodular objectives), so they inherit
    its guarantee
  * community-aware, pre-filter + CELF, growth & recency: heuristics
"""
from __future__ import annotations

import heapq
import math
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from graphiq_engine import CoverageState

from .context import Filters, OptContext
from .result import AuditRow, OptimizationResult

COST_BENEFIT = "cost_benefit"
UNIT_COST = "unit_cost"

GUARANTEE_BEST_OF = ("(1/2)(1 - 1/e) ~ 0.316 of the optimum of sigma_hat for the budgeted problem "
                     "(max of cost-benefit greedy, unit-cost greedy and best singleton); "
                     "(1 - 1/e) ~ 0.632 when only a seed count k constrains the portfolio")
NO_GUARANTEE = "none: heuristic, no approximation guarantee"
LOCKED_REASON = "locked by the user: required seed, added before optimisation"


# ── recording ──────────────────────────────────────────────────────────────
class Recorder:
    def __init__(self, ctx: OptContext, state: CoverageState, budget: float):
        self.ctx, self.state, self.budget = ctx, state, budget
        self.rows: List[AuditRow] = []
        self.spent = 0.0
        self.ids = ctx.engine.cg.ids
        for i in ctx.locked:  # required seeds enter first, in the order given, and are paid for
            self.add(i, LOCKED_REASON)

    def remaining(self) -> float:
        return self.budget - self.spent

    def add(self, i: int, reason: str) -> AuditRow:
        cost = float(self.ctx.cost(i))
        before = self.state.spread
        rem_before = self.remaining()
        gain = self.state.add(i)
        self.spent += cost
        row = AuditRow(
            selection_order=len(self.rows) + 1,
            influencer_id=self.ids[i],
            cost=cost,
            remaining_budget_before=rem_before,
            remaining_budget_after=self.remaining(),
            expected_spread_before=before,
            expected_spread_after=self.state.spread,
            marginal_gain=gain,
            selection_ratio=gain / cost,
            community=self.ctx.community_of(i),
            selection_reason=reason,
        )
        self.rows.append(row)
        return row


def _score(rule: str, gain: float, cost: float) -> float:
    return gain / cost if rule == COST_BENEFIT else gain


def _better(score: float, nid: str, best_score: float, best_id: Optional[str]) -> bool:
    """Larger score wins; ties go to the lexicographically smaller id (deterministic)."""
    return best_id is None or score > best_score or (score == best_score and nid < best_id)


RULE_REASON = {
    COST_BENEFIT: "highest marginal gain per INR among affordable candidates",
    UNIT_COST: "highest marginal gain among affordable candidates",
}


# ── plain (non-lazy) greedy ────────────────────────────────────────────────
def greedy_run(ctx: OptContext, candidates: Sequence[int], budget: float, rule: str,
               max_seeds: Optional[int] = None) -> Recorder:
    """Baseline greedy: re-evaluates every remaining candidate at every step."""
    rec = Recorder(ctx, ctx.new_state(), budget)
    ids = rec.ids
    pool = list(candidates)
    while True:
        if max_seeds is not None and len(rec.rows) >= max_seeds:
            break
        pool = [i for i in pool if ctx.cost(i) <= rec.remaining() + 1e-9]
        if not pool:
            break
        gains = rec.state.gains(pool)
        best, best_s, best_id, best_g = None, -math.inf, None, 0.0
        for i, g in zip(pool, gains.tolist()):
            s = _score(rule, g, ctx.cost(i))
            if _better(s, ids[i], best_s, best_id):
                best, best_s, best_id, best_g = i, s, ids[i], g
        if best is None or best_g <= 0:
            break
        rec.add(best, RULE_REASON[rule])
        pool.remove(best)
    return rec


# ── CELF (lazy greedy) ─────────────────────────────────────────────────────
def lazy_select(rec: Recorder, candidates: Sequence[int], budget_limit: float, rule: str,
                reason: str, max_seeds: Optional[int] = None,
                allowed: Optional[Callable[[int], bool]] = None) -> int:
    """
    CELF on a shared state: priority queue of cached upper bounds (stale
    gains), re-evaluate the top until it is fresh, then select it. Spends at
    most ``budget_limit`` (on top of what rec already spent). Returns the
    number of seeds added.
    """
    ctx, st, ids = rec.ctx, rec.state, rec.ids
    start_spent, added = rec.spent, 0
    cands = [i for i in candidates if ctx.cost(i) <= budget_limit + 1e-9 and (allowed is None or allowed(i))]
    gains = st.gains(cands)
    stamp0 = len(st.seeds)
    heap = [(-_score(rule, g, ctx.cost(i)), ids[i], i, stamp0) for i, g in zip(cands, gains.tolist())]
    heapq.heapify(heap)
    while heap:
        if max_seeds is not None and added >= max_seeds:
            break
        neg, nid, i, stamp = heapq.heappop(heap)
        cost = ctx.cost(i)
        if (rec.spent - start_spent) + cost > budget_limit + 1e-9:
            continue  # spend only grows: this candidate can never fit again
        if allowed is not None and not allowed(i):
            continue
        if stamp == len(st.seeds):  # fresh: it is the true maximum
            if -neg <= 0:
                break
            rec.add(i, reason)
            added += 1
            continue
        g = st.gain(i)
        heapq.heappush(heap, (-_score(rule, g, cost), nid, i, len(st.seeds)))
    return added


def celf_run(ctx: OptContext, candidates: Sequence[int], budget: float, rule: str,
             max_seeds: Optional[int] = None) -> Recorder:
    rec = Recorder(ctx, ctx.new_state(), budget)
    extra = None if max_seeds is None else max(0, max_seeds - len(rec.rows))  # locked seeds count
    lazy_select(rec, candidates, rec.remaining(), rule, RULE_REASON[rule] + " (CELF lazy evaluation)", extra)
    return rec


# ── CELF++ ─────────────────────────────────────────────────────────────────
def celfpp_run(ctx: OptContext, candidates: Sequence[int], budget: float, rule: str,
               max_seeds: Optional[int] = None) -> Recorder:
    """
    CELF++ (Goyal, Lu & Lakshmanan 2011), budget-aware by ranking on
    rule-score (gain/cost for cost-benefit, gain for unit cost).

    Each candidate u carries:
      mg1        Delta(u | S) when last evaluated
      prev_best  the best candidate (by score) evaluated earlier in the same
                 iteration, at the time u was evaluated
      mg2        Delta(u | S + prev_best)
      flag       |S| when mg1 was computed
    Popping u: if flag == |S|, select u. If prev_best was the seed added in
    the previous iteration (and u was evaluated in that iteration), then
    mg1 = mg2 exactly and no simulation is needed. Otherwise recompute mg1,
    and mg2 against the current iteration's best so far.
    """
    rec = Recorder(ctx, ctx.new_state(), budget)
    st, ids = rec.state, rec.ids
    cands = [i for i in candidates if ctx.cost(i) <= rec.remaining() + 1e-9]
    info: Dict[int, list] = {}
    k0 = len(st.seeds)  # locked seeds already in the state
    heap = []
    cur_best: Optional[int] = None
    cur_best_s = -math.inf
    for i in cands:  # first iteration (S empty)
        mg1 = st.gain(i)
        prev = cur_best
        mg2 = st.gain_given(i, prev) if prev is not None else mg1
        info[i] = [mg1, prev, mg2, k0]
        s = _score(rule, mg1, ctx.cost(i))
        if _better(s, ids[i], cur_best_s, ids[cur_best] if cur_best is not None else None):
            cur_best, cur_best_s = i, s
        heap.append((-s, ids[i], i))
    heapq.heapify(heap)
    last_seed: Optional[int] = None
    cur_best, cur_best_s = None, -math.inf
    saved = 0
    while heap:
        if max_seeds is not None and len(rec.rows) >= max_seeds:
            break
        neg, nid, i = heapq.heappop(heap)
        cost = ctx.cost(i)
        if rec.spent + cost > budget + 1e-9:
            continue
        mg1, prev, mg2, flag = info[i]
        k = len(st.seeds)
        if flag == k:
            if mg1 <= 0:
                break
            rec.add(i, RULE_REASON[rule] + " (CELF++)")
            last_seed = i
            cur_best, cur_best_s = None, -math.inf
            continue
        if prev is not None and prev == last_seed and flag == k - 1:
            mg1, flag = mg2, k  # exact: Delta(i | S_prev + last_seed) = Delta(i | S)
            prev, mg2 = None, mg1
            saved += 1
        else:
            mg1 = st.gain(i)
            prev = cur_best
            mg2 = st.gain_given(i, prev) if prev is not None else mg1
            flag = k
        info[i] = [mg1, prev, mg2, flag]
        s = _score(rule, mg1, cost)
        if _better(s, nid, cur_best_s, ids[cur_best] if cur_best is not None else None):
            cur_best, cur_best_s = i, s
        heapq.heappush(heap, (-s, nid, i))
    rec.details = {"reevaluations_saved_by_prev_best": saved}
    return rec


# ── best singleton + "best-of" budgeted wrapper ────────────────────────────
def best_singleton_run(ctx: OptContext, candidates: Sequence[int], budget: float,
                       max_seeds: Optional[int] = None) -> Recorder:
    rec = Recorder(ctx, ctx.new_state(), budget)
    cands = [i for i in candidates if ctx.cost(i) <= rec.remaining() + 1e-9]
    if cands and (max_seeds is None or len(rec.rows) < max_seeds):
        g = rec.state.gains(cands)
        best, best_g, best_id = None, -math.inf, None
        for i, gi in zip(cands, g.tolist()):
            if _better(gi, rec.ids[i], best_g, best_id):
                best, best_g, best_id = i, gi, rec.ids[i]
        if best is not None and best_g > 0:
            rec.add(best, "best single affordable influencer (budgeted-greedy correction)")
    return rec


def best_of(ctx: OptContext, candidates: Sequence[int], budget: float, runner,
            max_seeds: Optional[int] = None) -> Tuple[Recorder, dict]:
    """Run cost-benefit and unit-cost variants plus the best singleton; keep the best."""
    runs = {
        COST_BENEFIT: runner(ctx, candidates, budget, COST_BENEFIT, max_seeds),
        UNIT_COST: runner(ctx, candidates, budget, UNIT_COST, max_seeds),
        "best_singleton": best_singleton_run(ctx, candidates, budget, max_seeds),
    }
    order = [COST_BENEFIT, UNIT_COST, "best_singleton"]
    winner = max(order, key=lambda k: (runs[k].state.spread, -order.index(k)))
    evals = sum(r.state.evaluations for r in runs.values())
    details = {
        "selected_variant": winner,
        "variant_spreads": {k: round(r.state.spread, 6) for k, r in runs.items()},
        "variant_seed_counts": {k: len(r.rows) for k, r in runs.items()},
        "gain_evaluations_all_variants": evals,
    }
    extra = getattr(runs[winner], "details", None)
    if extra:
        details.update(extra)
    return runs[winner], details


# ── public optimizers ──────────────────────────────────────────────────────
def _result(key, name, impl, classification, guarantee, budget, rec: Recorder, t0, evals, details=None):
    return OptimizationResult(
        key=key, name=name, implementation_type=impl, classification=classification,
        guarantee=guarantee, budget=budget, seeds=[r.influencer_id for r in rec.rows],
        audit=rec.rows, optimizer_spread=rec.state.spread, runtime_s=time.perf_counter() - t0,
        gain_evaluations=evals, details=details or {},
    )


def run_greedy(ctx: OptContext, budget: float, filters: Filters, max_seeds: Optional[int] = None) -> OptimizationResult:
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    rec, det = best_of(ctx, cands, budget, greedy_run, max_seeds)
    return _result("greedy", "Greedy (budgeted best-of)",
                   "plain greedy on unified IC marginal gains: cost-benefit, unit-cost and best-singleton variants",
                   "approximation", GUARANTEE_BEST_OF, budget, rec, t0, det["gain_evaluations_all_variants"],
                   {**det, "candidates": len(cands)})


def run_celf(ctx: OptContext, budget: float, filters: Filters, max_seeds: Optional[int] = None) -> OptimizationResult:
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    rec, det = best_of(ctx, cands, budget, celf_run, max_seeds)
    return _result("celf", "CELF",
                   "lazy-forward greedy (priority queue of cached upper bounds) on unified IC marginal gains, "
                   "best-of cost-benefit / unit-cost / best singleton",
                   "approximation", GUARANTEE_BEST_OF + "; same selections as plain greedy",
                   budget, rec, t0, det["gain_evaluations_all_variants"], {**det, "candidates": len(cands)})


def run_celfpp(ctx: OptContext, budget: float, filters: Filters, max_seeds: Optional[int] = None) -> OptimizationResult:
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    rec, det = best_of(ctx, cands, budget, celfpp_run, max_seeds)
    return _result("celf_pp", "CELF++",
                   "CELF++ (mg1 / prev_best / mg2 / flag caching) on unified IC marginal gains, ranked by "
                   "gain per INR (cost-benefit) or gain (unit cost), best-of with best singleton",
                   "approximation", GUARANTEE_BEST_OF + "; same selections as plain greedy",
                   budget, rec, t0, det["gain_evaluations_all_variants"], {**det, "candidates": len(cands)})


def run_blii(ctx: OptContext, budget: float, filters: Filters, max_seeds: Optional[int] = None) -> OptimizationResult:
    """
    BLII: Budget-aware Local Iterative Influence. Each step adds the
    affordable candidate with the highest Delta(v|S)/cost(v). After adding s,
    only candidates whose reachable set touches nodes newly covered by s can
    change gain; BLII recomputes exactly those (local update) and keeps every
    other gain, which is still exact. The objective is the unified sigma_hat,
    so audience already activated by earlier seeds is never credited twice.
    Selections equal plain cost-benefit greedy; no best-singleton correction,
    hence no constant-factor guarantee.
    """
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    rec = Recorder(ctx, ctx.new_state(), budget)
    st, ids = rec.state, rec.ids
    gains = dict(zip(cands, st.gains(cands).tolist()))
    pool = set(cands)
    local_updates = 0
    while pool:
        if max_seeds is not None and len(rec.rows) >= max_seeds:
            break
        best, best_s, best_id = None, -math.inf, None
        for i in list(pool):
            c = ctx.cost(i)
            if c > rec.remaining() + 1e-9:
                pool.discard(i)  # remaining budget only shrinks
                continue
            s = gains[i] / c
            if _better(s, ids[i], best_s, best_id):
                best, best_s, best_id = i, s, ids[i]
        if best is None or gains[best] <= 0:
            break
        rec.add(best, "highest marginal gain per INR (BLII local iterative update)")
        pool.discard(best)
        touched = [i for i in st.affected_by_last_add() if i in pool]
        if touched:
            gains.update(zip(touched, st.gains(touched).tolist()))
            local_updates += len(touched)
    return _result("blii", "BLII",
                   "cost-benefit greedy on unified IC marginal gains with exact local gain updates",
                   "heuristic", "none: cost-benefit greedy ratio without best-singleton correction "
                   "(use Greedy/CELF/CELF++ for the (1/2)(1-1/e) guarantee)",
                   budget, rec, t0, st.evaluations, {"candidates": len(cands), "local_gain_updates": local_updates})


def allocate_community_budgets(budget: float, weights: Dict[int, float], min_cost: Dict[int, float],
                               max_share: Optional[float] = None) -> Dict[int, float]:
    """
    Proportional allocation B_k = B * w_k / sum(w) over communities that can
    afford at least their cheapest eligible member. Communities whose share is
    below that cost get 0 and their share is redistributed to the others
    (repeated until every funded community is feasible). Budgets are never
    raised to a member's cost. An optional cap limits any community to
    max_share * B; capped surplus is left unallocated (used by reallocation).
    """
    active = {k for k, w in weights.items() if w > 0}
    alloc: Dict[int, float] = {k: 0.0 for k in weights}
    while active:
        total_w = sum(weights[k] for k in active)
        share = {k: budget * weights[k] / total_w for k in active}
        infeasible = {k for k in active if share[k] + 1e-9 < min_cost[k]}
        if not infeasible:
            alloc.update(share)
            break
        active -= infeasible
    if max_share is not None:
        cap = max_share * budget
        alloc = {k: min(v, cap) for k, v in alloc.items()}
    return alloc


def run_community(ctx: OptContext, budget: float, filters: Filters, allocation: str = "size",
                  max_seeds_per_community: Optional[int] = None,
                  max_budget_share_per_community: Optional[float] = None,
                  reallocate_leftover: bool = True) -> OptimizationResult:
    """
    1. communities from the deterministic Louvain partition;
    2. community size (all members) and eligible members;
    3. weights: "size" (members) or "influence" (sum of eligible singleton gains);
    4. feasible proportional allocation (allocate_community_budgets);
    5. CELF (cost-benefit) inside each community on ONE shared coverage state,
       so a node reached from two communities is counted once;
    6. optional reallocation of unspent budget across all communities, still
       respecting the diversity caps;
    7. the combined portfolio is evaluated by the global IC engine.
    """
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    rec = Recorder(ctx, ctx.new_state(), budget)
    groups: Dict[int, List[int]] = {}
    for i in cands:
        groups.setdefault(ctx.community_of(i), []).append(i)
    sizes: Dict[int, int] = {}
    for c in ctx.partition.values():
        sizes[int(c)] = sizes.get(int(c), 0) + 1
    if allocation == "influence":
        g0 = dict(zip(cands, rec.state.gains(cands).tolist())) if cands else {}
        weights = {k: float(sum(g0[i] for i in m)) for k, m in groups.items()}
    elif allocation == "size":
        weights = {k: float(sizes.get(k, len(m))) for k, m in groups.items()}
    else:
        raise ValueError("allocation must be 'size' or 'influence'")
    min_cost = {k: min(ctx.cost(i) for i in m) for k, m in groups.items()}
    alloc = allocate_community_budgets(budget, weights, min_cost, max_budget_share_per_community)

    per_comm_spent: Dict[int, float] = {k: 0.0 for k in groups}
    per_comm_seeds: Dict[int, int] = {k: 0 for k in groups}
    cap_budget = (max_budget_share_per_community * budget) if max_budget_share_per_community else None

    def allowed(i: int) -> bool:
        k = ctx.community_of(i)
        if max_seeds_per_community is not None and per_comm_seeds.get(k, 0) >= max_seeds_per_community:
            return False
        if cap_budget is not None and per_comm_spent.get(k, 0.0) + ctx.cost(i) > cap_budget + 1e-9:
            return False
        return True

    def track(start_rows: int) -> None:
        for r in rec.rows[start_rows:]:
            per_comm_spent[r.community] = per_comm_spent.get(r.community, 0.0) + r.cost
            per_comm_seeds[r.community] = per_comm_seeds.get(r.community, 0) + 1

    track(0)  # locked seeds count towards their community's caps

    for k in sorted(alloc, key=lambda c: (-alloc[c], c)):
        if alloc[k] <= 0:
            continue
        start = len(rec.rows)
        limit = min(alloc[k], rec.remaining())
        lazy_select(rec, groups[k], limit, COST_BENEFIT,
                    f"community {k}: best gain per INR within its allocation of {alloc[k]:,.2f} INR",
                    max_seeds=max_seeds_per_community, allowed=allowed)
        track(start)

    leftover_before = rec.remaining()
    if reallocate_leftover and rec.remaining() > 0:
        chosen = set(rec.state.seeds)
        start = len(rec.rows)
        pool = [i for i in cands if i not in chosen]
        # re-check caps after every addition by re-running lazily one seed at a time
        while True:
            n_before = len(rec.rows)
            lazy_select(rec, [i for i in pool if i not in set(rec.state.seeds)], rec.remaining(), COST_BENEFIT,
                        "leftover budget: best gain per INR across communities (diversity caps respected)",
                        max_seeds=1, allowed=allowed)
            track(n_before)
            if len(rec.rows) == n_before:
                break
        _ = start
    funded = {k: round(v, 2) for k, v in alloc.items() if v > 0}
    return _result("community", "Community-aware optimizer",
                   f"deterministic Louvain communities, feasible proportional budget allocation by {allocation}, "
                   "CELF inside each community on a shared global IC state, global IC evaluation",
                   "heuristic", NO_GUARANTEE, budget, rec, t0, rec.state.evaluations, {
                       "candidates": len(cands), "communities_with_candidates": len(groups),
                       "communities_funded": len(funded), "allocation_rule": allocation,
                       "allocations": funded, "leftover_before_reallocation": round(leftover_before, 2),
                       "max_seeds_per_community": max_seeds_per_community,
                       "max_budget_share_per_community": max_budget_share_per_community,
                       "seeds_per_community": {k: v for k, v in per_comm_seeds.items() if v},
                   })


PREFILTER_WEIGHTS = {"one_hop_reach": 0.40, "influence_pr": 0.30, "log_followers": 0.15, "engagement_rate": 0.15}


def run_prefilter_celf(ctx: OptContext, budget: float, filters: Filters, candidate_fraction: float = 0.30,
                       min_candidates: int = 10, max_seeds: Optional[int] = None) -> OptimizationResult:
    """
    Heuristic pre-filter + CELF (replaces the mislabelled "GraphSAGE + CELF++";
    there is no trained model). Score each eligible creator with
        0.40 * one_hop_reach + 0.30 * influence_pr + 0.15 * log(followers) + 0.15 * engagement_rate
    (each min-max normalised over eligible creators), keep the top
    candidate_fraction, then run budgeted best-of CELF on the shortlist and
    evaluate with the global IC engine. CELF's guarantee holds only relative
    to the shortlist, so the method as a whole is a heuristic.
    """
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    f = ctx.features()
    ids = ctx.engine.cg.ids
    if cands:
        score = (PREFILTER_WEIGHTS["one_hop_reach"] * ctx.normalised(f["one_hop_reach"], cands)
                 + PREFILTER_WEIGHTS["influence_pr"] * ctx.normalised(f["influence_pr"], cands)
                 + PREFILTER_WEIGHTS["log_followers"] * ctx.normalised(np.log1p(f["followers"]), cands)
                 + PREFILTER_WEIGHTS["engagement_rate"] * ctx.normalised(f["engagement_rate"], cands))
        order = sorted(range(len(cands)), key=lambda j: (-score[j], ids[cands[j]]))
        n_keep = min(len(cands), max(min_candidates, int(round(len(cands) * candidate_fraction))))
        shortlist = [cands[j] for j in order[:n_keep]]
        scores = {cands[j]: float(score[j]) for j in order[:n_keep]}
    else:
        shortlist, scores = [], {}
    rec, det = best_of(ctx, shortlist, budget, celf_run, max_seeds)
    for r in rec.rows:
        j = ctx.engine.cg.index[r.influencer_id]
        if j in scores:  # locked seeds bypass the pre-filter
            r.selection_reason += f"; pre-filter score {scores[j]:.4f}"
    return _result("prefilter_celf", "Heuristic Pre-filter + CELF",
                   "documented weighted feature score (no trained model) to shortlist candidates, then CELF",
                   "heuristic", "none overall; CELF's (1/2)(1-1/e) bound applies only within the shortlist",
                   budget, rec, t0, det["gain_evaluations_all_variants"],
                   {**det, "candidates": len(cands), "shortlist_size": len(shortlist),
                    "candidate_fraction": candidate_fraction, "feature_weights": PREFILTER_WEIGHTS})


GROWTH_RECENCY_WEIGHTS = {"growth_percentage": 0.40, "out_recency": 0.30, "one_hop_reach": 0.30}


def run_growth_recency(ctx: OptContext, budget: float, filters: Filters,
                       max_seeds: Optional[int] = None) -> OptimizationResult:
    """
    Growth and Recency Heuristic (replaces the mislabelled "Temporal
    GNN-LSTM": the dataset has no time-stamped snapshots, so no temporal model
    can be trained or validated, and nothing here predicts the future).
        score = 0.40 * growth_percentage   (raw, negative growth kept: lowest maps to 0)
              + 0.30 * out_recency         (mean exp(-days since last interaction / 30) over OUTGOING edges)
              + 0.30 * one_hop_reach       (sum of p_eff over outgoing edges)
    each min-max normalised over eligible creators. Creators are taken in
    descending score / cost while they fit the budget. Spread and marginal
    gains are then measured with the unified IC engine.
    """
    t0 = time.perf_counter()
    cands = ctx.eligible(filters, budget)
    f = ctx.features()
    rec = Recorder(ctx, ctx.new_state(), budget)
    ids = rec.ids
    if cands:
        score = (GROWTH_RECENCY_WEIGHTS["growth_percentage"] * ctx.normalised(f["growth_percentage"], cands)
                 + GROWTH_RECENCY_WEIGHTS["out_recency"] * ctx.normalised(f["out_recency"], cands)
                 + GROWTH_RECENCY_WEIGHTS["one_hop_reach"] * ctx.normalised(f["one_hop_reach"], cands))
        ranked = sorted(range(len(cands)), key=lambda j: (-(score[j] / ctx.cost(cands[j])), ids[cands[j]]))
        for j in ranked:
            if max_seeds is not None and len(rec.rows) >= max_seeds:
                break
            i = cands[j]
            if ctx.cost(i) <= rec.remaining() + 1e-9:
                rec.add(i, f"growth/recency score {score[j]:.4f} per INR rank (heuristic)")
    return _result("growth_recency", "Growth and Recency Heuristic",
                   "documented weighted score of growth, outgoing recency and one-hop reach; "
                   "knapsack fill by score per INR; no temporal model",
                   "heuristic", NO_GUARANTEE, budget, rec, t0, rec.state.evaluations,
                   {"candidates": len(cands), "feature_weights": GROWTH_RECENCY_WEIGHTS})


OPTIMIZERS = {
    "blii": run_blii,
    "greedy": run_greedy,
    "celf": run_celf,
    "celf_pp": run_celfpp,
    "community": run_community,
    "prefilter_celf": run_prefilter_celf,
    "growth_recency": run_growth_recency,
}
