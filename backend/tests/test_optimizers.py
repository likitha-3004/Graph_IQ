"""
Optimizer validation.

Small fixtures are solved exactly by exhaustive search over every feasible
portfolio, using the same objective the optimizers maximise (sigma_hat on the
optimizer worlds) and, separately, the exact sigma (full enumeration of
live-edge outcomes).
"""
import itertools
import math

import networkx as nx
import pytest

from graphiq_engine import SpreadEngine
from graphiq_opt import (
    OPTIMIZERS,
    Filters,
    OptContext,
    allocate_community_budgets,
    compare,
    louvain_partition,
)

P = "influence_probability"
HALF_1_1E = 0.5 * (1 - 1 / math.e)


def make_graph(edges, nodes):
    """nodes: {id: (cost, active, niche, industry)}"""
    G = nx.DiGraph()
    for n, (cost, active, niche, industry) in nodes.items():
        G.add_node(n, cost_quote=cost, account_active=active, niche=niche, industry=industry,
                   followers=100, engagement_rate=0.03, growth_percentage=5.0)
    for u, v, p in edges:
        G.add_edge(u, v, **{P: p, "last_interaction": 5})
    return G


def ctx_for(G, sims=2000):
    E = SpreadEngine(G, dataset_hash="fixture")
    return OptContext(E, G, louvain_partition(G, 1), opt_simulations=sims, opt_seed=5,
                      eval_simulations=sims, eval_seed=6)


def exhaustive(ctx, budget, filters=Filters(), exact=False):
    """Best feasible portfolio by brute force (objective = sigma_hat, or exact sigma)."""
    cands = ctx.eligible(filters, budget)
    ids = ctx.engine.cg.ids
    best, best_val = (), 0.0
    for r in range(1, len(cands) + 1):
        for S in itertools.combinations(cands, r):
            if sum(ctx.cost(i) for i in S) > budget + 1e-9:
                continue
            if exact:
                val = ctx.engine.exact_expected_spread([ids[i] for i in S])
            else:
                st = ctx.new_state()
                for i in S:
                    st.add(i)
                val = st.spread
            if val > best_val + 1e-12:
                best, best_val = S, val
    return [ids[i] for i in best], best_val


# Overlapping audiences, unequal costs: hub "h" is expensive and overlaps with a and b.
OVERLAP_NODES = {
    "h": (900.0, True, "Payments", "FinTech"),
    "a": (300.0, True, "Payments", "FinTech"),
    "b": (300.0, True, "Payments", "FinTech"),
    "c": (250.0, True, "Cloud Security", "Cybersecurity"),
    "x1": (100.0, True, "Payments", "FinTech"),
    "x2": (100.0, True, "Payments", "FinTech"),
    "x3": (100.0, True, "Payments", "FinTech"),
    "y1": (100.0, True, "Cloud Security", "Cybersecurity"),
    "y2": (100.0, False, "Cloud Security", "Cybersecurity"),  # inactive
}
OVERLAP_EDGES = [("h", "x1", 0.9), ("h", "x2", 0.9), ("h", "x3", 0.9), ("a", "x1", 0.8), ("a", "x2", 0.8),
                 ("b", "x2", 0.8), ("b", "x3", 0.8), ("c", "y1", 0.9), ("c", "y2", 0.9), ("x1", "y1", 0.2)]


@pytest.fixture(scope="module")
def overlap_ctx():
    return ctx_for(make_graph(OVERLAP_EDGES, OVERLAP_NODES))


@pytest.mark.parametrize("budget", [100, 350, 600, 900, 1200, 2000])
@pytest.mark.parametrize("key", list(OPTIMIZERS))
def test_feasible_eligible_and_bounded_gap(overlap_ctx, key, budget):
    ctx = overlap_ctx
    res = OPTIMIZERS[key](ctx, budget, Filters())
    assert res.total_cost <= budget + 1e-9
    for s in res.seeds:
        a = ctx.G.nodes[s]
        assert a["account_active"] and a["cost_quote"] > 0
    assert len(set(res.seeds)) == len(res.seeds)
    _, opt = exhaustive(ctx, budget)
    gap = (opt - res.optimizer_spread) / opt if opt else 0.0
    assert gap >= -1e-9  # nothing beats the exhaustive optimum of the same objective
    if res.classification == "approximation":
        assert res.optimizer_spread >= HALF_1_1E * opt - 1e-9


@pytest.mark.parametrize("budget", [350, 900, 1200, 2000])
def test_approximation_algorithms_near_exact_optimum(overlap_ctx, budget):
    """Against the EXACT sigma (live-edge enumeration), not just the sampled objective."""
    ctx = overlap_ctx
    _, opt_exact = exhaustive(ctx, budget, exact=True)
    for key in ("greedy", "celf", "celf_pp"):
        res = OPTIMIZERS[key](ctx, budget, Filters())
        val = ctx.engine.exact_expected_spread(res.seeds)
        assert val >= HALF_1_1E * opt_exact - 1e-9
        assert val >= 0.85 * opt_exact  # observed: within 15% on these fixtures


def test_lazy_variants_select_exactly_what_greedy_selects(overlap_ctx, full_opt_ctx):
    for ctx, budgets in ((overlap_ctx, [350, 900, 2000]), (full_opt_ctx, [8000, 30000])):
        for b in budgets:
            g = OPTIMIZERS["greedy"](ctx, b, Filters())
            assert OPTIMIZERS["celf"](ctx, b, Filters()).seeds == g.seeds
            assert OPTIMIZERS["celf_pp"](ctx, b, Filters()).seeds == g.seeds
            assert g.details["selected_variant"] in ("cost_benefit", "unit_cost", "best_singleton")


def test_blii_equals_cost_benefit_greedy(full_opt_ctx):
    from graphiq_opt import COST_BENEFIT, greedy_run

    ctx = full_opt_ctx
    for b in (5000, 25000):
        cands = ctx.eligible(Filters(), b)
        plain = [r.influencer_id for r in greedy_run(ctx, cands, b, COST_BENEFIT).rows]
        assert OPTIMIZERS["blii"](ctx, b, Filters()).seeds == plain


def test_best_singleton_correction_matters():
    """Cost-benefit alone picks the cheap leaf; the best-of rule keeps the expensive hub."""
    nodes = {"hub": (1000.0, True, "SaaS Growth", "SaaS"), "cheap": (1.0, True, "SaaS Growth", "SaaS")}
    nodes.update({f"l{i}": (5000.0, True, "SaaS Growth", "SaaS") for i in range(8)})
    edges = [("hub", f"l{i}", 1.0) for i in range(8)]
    ctx = ctx_for(make_graph(edges, nodes), sims=50)
    budget = 1000.0
    blii = OPTIMIZERS["blii"](ctx, budget, Filters())
    greedy = OPTIMIZERS["greedy"](ctx, budget, Filters())
    assert blii.seeds == ["cheap"] and blii.optimizer_spread == 1.0
    assert greedy.seeds == ["hub"] and greedy.optimizer_spread == 9.0


def test_audit_trail_consistency(full_opt_ctx):
    ctx = full_opt_ctx
    for key in OPTIMIZERS:
        res = OPTIMIZERS[key](ctx, 20000, Filters())
        rem = 20000.0
        spread = 0.0
        for k, r in enumerate(res.audit, 1):
            assert r.selection_order == k
            assert r.remaining_budget_before == pytest.approx(rem)
            assert r.remaining_budget_after == pytest.approx(rem - r.cost)
            assert r.expected_spread_before == pytest.approx(spread)
            assert r.marginal_gain == pytest.approx(r.expected_spread_after - r.expected_spread_before)
            assert r.marginal_gain >= 0
            assert r.selection_ratio == pytest.approx(r.marginal_gain / r.cost)
            assert r.community == ctx.partition[r.influencer_id]
            assert r.selection_reason
            rem, spread = r.remaining_budget_after, r.expected_spread_after
        assert spread == pytest.approx(res.optimizer_spread)
        assert rem >= -1e-9


def test_no_feasible_and_single_feasible_candidate(overlap_ctx):
    for key in OPTIMIZERS:
        assert OPTIMIZERS[key](overlap_ctx, 50, Filters()).seeds == []  # cheapest costs 100
    only = OPTIMIZERS["celf"](overlap_ctx, 1000, Filters(niche="cloud security"))
    # eligible: c (250) and y1 (100); y2 is inactive
    assert set(only.seeds) <= {"c", "y1"} and "y2" not in only.seeds


def test_inactive_never_selected_and_filters_respected(full_opt_ctx):
    ctx = full_opt_ctx
    for key in OPTIMIZERS:
        res = OPTIMIZERS[key](ctx, 30000, Filters(industry="fintech"))
        for s in res.seeds:
            a = ctx.G.nodes[s]
            assert a["account_active"] and a["industry"] == "FinTech"
    empty = OPTIMIZERS["celf"](ctx, 30000, Filters(niche=""))  # empty filter = no filter
    assert empty.seeds == OPTIMIZERS["celf"](ctx, 30000, Filters()).seeds
    none = OPTIMIZERS["celf"](ctx, 30000, Filters(niche="no such niche"))
    assert none.seeds == []


def test_disconnected_communities():
    nodes, edges = {}, []
    for c in range(3):
        hub = f"h{c}"
        nodes[hub] = (200.0 + 50 * c, True, "Payments", "FinTech")
        for j in range(4):
            leaf = f"c{c}_{j}"
            nodes[leaf] = (500.0, True, "Payments", "FinTech")
            edges.append((hub, leaf, 0.7))
    ctx = ctx_for(make_graph(edges, nodes), sims=500)
    res = OPTIMIZERS["community"](ctx, 800, Filters())
    hubs = [s for s in res.seeds if s.startswith("h")]
    assert len(hubs) >= 2  # budget spread over components rather than one
    assert res.total_cost <= 800
    ev = ctx.engine.expected_spread(res.seeds, 500, 6).expected_spread
    assert ev <= sum(ctx.engine.expected_spread([s], 500, 6).expected_spread for s in res.seeds) + 1e-9


def test_community_allocation_is_proportional_and_feasible():
    alloc = allocate_community_budgets(1000, {1: 6, 2: 3, 3: 1}, {1: 100, 2: 100, 3: 150})
    # community 3's share (100) cannot buy its cheapest member (150): dropped, not raised
    assert alloc[3] == 0
    assert alloc[1] == pytest.approx(1000 * 6 / 9) and alloc[2] == pytest.approx(1000 * 3 / 9)
    assert sum(alloc.values()) == pytest.approx(1000)
    capped = allocate_community_budgets(1000, {1: 6, 2: 3, 3: 1}, {1: 10, 2: 10, 3: 10}, max_share=0.4)
    assert max(capped.values()) <= 400 + 1e-9


def test_community_diversity_cap(full_opt_ctx):
    res = OPTIMIZERS["community"](full_opt_ctx, 30000, Filters(), max_seeds_per_community=2)
    counts = {}
    for r in res.audit:
        counts[r.community] = counts.get(r.community, 0) + 1
    assert max(counts.values()) <= 2


@pytest.mark.parametrize("frac", [0.05, 0.3, 1.0])
def test_prefilter_candidate_sizes(full_opt_ctx, frac):
    res = OPTIMIZERS["prefilter_celf"](full_opt_ctx, 20000, Filters(), candidate_fraction=frac)
    n_elig = len(full_opt_ctx.eligible(Filters(), 20000))
    assert res.details["shortlist_size"] == min(n_elig, max(10, round(n_elig * frac)))
    if frac == 1.0:
        assert res.seeds == OPTIMIZERS["celf"](full_opt_ctx, 20000, Filters()).seeds


def test_growth_recency_keeps_negative_growth(full_opt_ctx):
    f = full_opt_ctx.features()
    assert (f["growth_percentage"] < 0).any()
    res = OPTIMIZERS["growth_recency"](full_opt_ctx, 20000, Filters())
    assert res.classification == "heuristic" and "temporal model" in res.implementation_type


def test_reproducible(full_opt_ctx):
    for key in OPTIMIZERS:
        a = OPTIMIZERS[key](full_opt_ctx, 15000, Filters())
        b = OPTIMIZERS[key](full_opt_ctx, 15000, Filters())
        assert a.seeds == b.seeds and a.optimizer_spread == b.optimizer_spread


def test_compare_uses_common_methodology(full_opt_ctx):
    out = compare(full_opt_ctx, 20000, Filters())
    assert set(out["results"]) == set(OPTIMIZERS)
    seeds = {(r["spread"]["random_seed"], r["spread"]["simulation_count"], r["spread"]["dataset_hash"])
             for r in out["results"].values()}
    assert len(seeds) == 1
    for r in out["results"].values():
        assert r["total_cost"] <= 20000
        assert r["classification"] in ("approximation", "heuristic")
        assert len(r["marginal_gain_history"]) == r["seeds_selected_count"]
        if r["expected_spread"] > 0:
            assert r["cost_per_activated_node"] == pytest.approx(r["total_cost"] / r["expected_spread"], rel=1e-3)
    names = " ".join(r["algorithm"] + r["implementation_type"] for r in out["results"].values())
    assert "GraphSAGE" not in names and "GNN" not in names and "LSTM" not in names
