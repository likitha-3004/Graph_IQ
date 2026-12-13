"""
Phase 9 — optimizer validation.

Small graphs: every feasible portfolio is enumerated and scored with the EXACT
expected spread (reference_ic, live-edge enumeration). Each optimizer's chosen
portfolio is scored the same way and its optimality gap is recorded:

    gap = 1 - sigma(S_alg) / sigma(S_opt)

Approximation algorithms must stay within their guarantee. Heuristics have no
guarantee: their gap is measured and reported, not bounded. Ties are accepted:
an optimizer need not pick the same portfolio as brute force when the spreads
are equal.

With GRAPHIQ_P9_ARTIFACTS=<dir> the measured gaps are written to
<dir>/optimality_gaps.json for the test report.
"""
import json
import math
import os
import statistics

import pytest

from graphiq_engine import SpreadEngine
from graphiq_opt import OPTIMIZERS, Filters, OptContext, compare, louvain_partition
from reference_ic import brute_force_optimum, exact_spread, random_instance

HALF_1_1E = 0.5 * (1 - 1 / math.e)          # budgeted cost-benefit + best singleton
# Classification follows the proofs, and matches each optimizer's own declared guarantee.
# BLII is cost-benefit greedy WITHOUT the best-singleton correction: no constant factor.
APPROX = {"greedy", "celf", "celf_pp"}
HEURISTIC = {"blii", "community", "prefilter_celf", "growth_recency"}
assert APPROX | HEURISTIC == set(OPTIMIZERS), "a new optimizer must be classified here"

BUDGETS_INR = [5_000, 10_000, 25_000, 50_000, 100_000]
INSTANCES = range(16)
GAPS: dict = {k: [] for k in OPTIMIZERS}


def ctx_for(G, sims=4000):
    return OptContext(SpreadEngine(G, dataset_hash="p9"), G, louvain_partition(G, 1),
                      opt_simulations=sims, opt_seed=7, eval_simulations=sims, eval_seed=8)


def eligible_ids(G, budget):
    return [v for v, a in G.nodes(data=True) if a["account_active"] and 0 < a["cost_quote"] <= budget]


@pytest.fixture(scope="module", autouse=True)
def _write_gaps():
    yield
    out = os.environ.get("GRAPHIQ_P9_ARTIFACTS")
    if not out:
        return
    os.makedirs(out, exist_ok=True)
    summary = {}
    for k, g in GAPS.items():
        if g:
            summary[k] = {"instances": len(g), "optimal": sum(1 for x in g if x <= 1e-9),
                          "mean_gap": statistics.fmean(g), "max_gap": max(g),
                          "class": "approximation" if k in APPROX else "heuristic"}
    with open(os.path.join(out, "optimality_gaps.json"), "w") as f:
        json.dump(summary, f, indent=2, sort_keys=True)


# ── exact optimality on small graphs ───────────────────────────────────────
@pytest.mark.parametrize("inst", INSTANCES)
def test_every_optimizer_against_exhaustive_exact_optimum(inst):
    G = random_instance(500 + inst, n=7, m=10)
    total_cost = sum(a["cost_quote"] for _, a in G.nodes(data=True))
    budget = round(total_cost * (0.25 + 0.05 * (inst % 4)), 2)       # 25–40% of all costs: real trade-offs
    cands = eligible_ids(G, budget)
    opt, winners, n_feasible = brute_force_optimum(G, budget, cands)
    assert n_feasible > 0 and opt > 0
    ctx = ctx_for(G)
    for key, fn in OPTIMIZERS.items():
        res = fn(ctx, budget, Filters())
        assert res.classification == ("approximation" if key in APPROX else "heuristic"), key
        S = list(res.seeds)
        assert len(S) == len(set(S)), (key, "duplicate seed")
        assert set(S) <= set(cands), (key, "ineligible seed")
        assert sum(G.nodes[v]["cost_quote"] for v in S) <= budget + 1e-6, (key, "over budget")
        val = exact_spread(G, S)
        assert val <= opt + 1e-9, (key, "beat the exhaustive optimum: the reference or the optimizer is wrong")
        gap = 1 - val / opt
        GAPS[key].append(gap)
        if key in APPROX:
            # guarantee is on sigma_hat (4,000 optimizer worlds); allow 2 points of sampling slack
            assert val >= (HALF_1_1E - 0.02) * opt, (key, val, opt)
        else:
            assert S, (key, "returned nothing although a feasible portfolio exists")


def test_ties_do_not_have_to_match_portfolio():
    # two identical isolated creators: either one is optimal
    import networkx as nx
    G = nx.DiGraph()
    for v in ("x", "y"):
        G.add_node(v, cost_quote=1000.0, account_active=True, niche="Payments", industry="FinTech",
                   followers=10, engagement_rate=0.02, growth_percentage=1.0)
    opt, winners, _ = brute_force_optimum(G, 1000.0, ["x", "y"])
    assert opt == 1.0 and sorted(winners) == [("x",), ("y",)]
    for key, fn in OPTIMIZERS.items():
        S = tuple(fn(ctx_for(G, 200), 1000.0, Filters()).seeds)
        assert S in winners, key


# ── budgets on the real dataset ────────────────────────────────────────────
@pytest.mark.parametrize("budget", BUDGETS_INR)
def test_budget_respected_by_every_optimizer_on_full_dataset(full_opt_ctx, budget):
    ctx = full_opt_ctx
    G = ctx.G
    for key, fn in OPTIMIZERS.items():
        res = fn(ctx, budget, Filters())
        S = list(res.seeds)
        cost = sum(float(G.nodes[v]["cost_quote"]) for v in S)
        assert S, (key, budget)
        assert cost <= budget + 1e-6, (key, budget, cost)
        assert len(S) == len(set(S))
        for v in S:
            a = G.nodes[v]
            assert a["account_active"] and 0 < float(a["cost_quote"]) <= budget
        assert res.remaining_budget == pytest.approx(budget - cost, abs=0.01)


# ── reproducibility ────────────────────────────────────────────────────────
def test_identical_inputs_give_identical_outputs(full_bundle):
    G = full_bundle.graph
    part = louvain_partition(G, 42)

    def fresh():  # brand-new engine and context each time: no shared caches
        return OptContext(SpreadEngine(G, dataset_hash=full_bundle.fingerprint), G, dict(part),
                          opt_simulations=200, opt_seed=101, eval_simulations=1000, eval_seed=2026)

    for f in (Filters(), Filters(niche="Security"), Filters(industry="FinTech")):
        a, b = compare(fresh(), 25_000, f), compare(fresh(), 25_000, f)
        for k in OPTIMIZERS:
            ra, rb = a["results"][k], b["results"][k]
            assert ra["selected_influencers"] == rb["selected_influencers"], (k, f)
            assert ra["expected_spread"] == rb["expected_spread"], (k, f)
        assert a["ranking_by_expected_spread"] == b["ranking_by_expected_spread"]


def test_louvain_partition_is_reproducible(full_bundle):
    assert louvain_partition(full_bundle.graph, 42) == louvain_partition(full_bundle.graph, 42)


# ── comparison fairness ────────────────────────────────────────────────────
def test_comparison_uses_one_methodology_and_ranks_by_expected_spread(full_opt_ctx):
    ctx = full_opt_ctx
    out = compare(ctx, 50_000, Filters())
    res = out["results"]
    assert set(res) == set(OPTIMIZERS)
    for k, r in res.items():
        sp = r["spread"]
        assert sp["simulation_count"] == ctx.eval_simulations and sp["random_seed"] == ctx.eval_seed
        assert sp["dataset_hash"] == ctx.engine.dataset_hash
        assert sp["probability_model"] == ctx.engine.probability_model_info()
        assert r["budget_allocated"] == 50_000
        # the reported spread is the IC expected spread of exactly these seeds on the shared eval worlds
        again = ctx.engine.expected_spread(r["selected_influencers"], ctx.eval_simulations, ctx.eval_seed,
                                           use_cache=False)
        assert r["expected_spread"] == pytest.approx(again.expected_spread)
        # follower totals are context only, never the score
        assert r["seed_followers_total"] != r["expected_spread"]
    ranked = [res[k]["expected_spread"] for k in out["ranking_by_expected_spread"]]
    assert ranked == sorted(ranked, reverse=True)


def test_comparison_applies_the_same_filters_to_every_algorithm(full_opt_ctx):
    ctx = full_opt_ctx
    f = Filters(industry="Cybersecurity")
    out = compare(ctx, 25_000, f)
    for k, r in out["results"].items():
        for v in r["selected_influencers"]:
            assert ctx.G.nodes[v]["industry"] == "Cybersecurity", (k, v)
