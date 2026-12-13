"""
Optimality gap against the exact optimum on small random graphs.

    cd backend
    python benchmarks/optimality_gap.py              # 60 instances -> benchmarks/results/optimality_gap.json
    python benchmarks/optimality_gap.py --instances 16

For each instance (tests/reference_ic.random_instance: 7 creators, 10 directed edges,
p in [0.05, 0.9], one inactive creator, budget 25-40% of total cost) every feasible
portfolio is scored with the EXACT Independent Cascade spread (enumeration of all
live-edge outcomes, tests/reference_ic.exact_spread), giving the true optimum of the
model objective. Each optimizer's portfolio is then scored with the same exact spread:

    gap = 1 - sigma(S_algorithm) / sigma(S_optimal)

Both the final optimizers (graphiq_opt) and the original selection code (executed verbatim
from data/legacy/main_v1.py) are measured. The first 16 instances are the ones asserted in
tests/test_p9_optimization.py. The ground truth here is the model optimum, not a real
campaign outcome.
"""
import argparse
import json
import math
import os
import random
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)
sys.path.insert(0, os.path.join(BACKEND, "tests"))
sys.path.insert(0, HERE)

from graphiq_engine import SpreadEngine  # noqa: E402
from graphiq_opt import OPTIMIZERS, Filters, OptContext, louvain_partition  # noqa: E402
from reference_ic import brute_force_optimum, exact_spread, random_instance  # noqa: E402
from evaluate_final import PAIRS, load_legacy_namespace  # noqa: E402


def with_legacy_aliases(G):
    """Add the attribute names the original code read (as graphiq_data.build_graph does)."""
    for _, a in G.nodes(data=True):
        a.update(cost=a["cost_quote"], engagement=a["engagement_rate"], active=a["account_active"],
                 growth=a["growth_percentage"], post_count=100)
    for _, _, d in G.edges(data=True):
        d.update(weight=d["influence_probability"], overlap=d["audience_overlap"], interaction_freq=1.0)
    return G


def summarise(gaps):
    rng = random.Random(0)
    boots = sorted(statistics.fmean(rng.choices(gaps, k=len(gaps))) for _ in range(2000))
    return {"instances": len(gaps), "exactly_optimal": sum(1 for g in gaps if g <= 1e-9),
            "mean_gap_pct": round(100 * statistics.fmean(gaps), 3),
            "mean_gap_ci95_pct": [round(100 * boots[49], 3), round(100 * boots[1949], 3)],
            "median_gap_pct": round(100 * statistics.median(gaps), 3),
            "max_gap_pct": round(100 * max(gaps), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instances", type=int, default=60)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "optimality_gap.json"))
    a = ap.parse_args()
    t0 = time.perf_counter()
    final_gaps = {k: [] for k in OPTIMIZERS}
    orig_gaps = {k: [] for k in PAIRS}
    for inst in range(a.instances):
        G = with_legacy_aliases(random_instance(500 + inst, n=7, m=10))
        total = sum(x["cost_quote"] for _, x in G.nodes(data=True))
        budget = round(total * (0.25 + 0.05 * (inst % 4)), 2)
        cands = [v for v, x in G.nodes(data=True) if x["account_active"] and 0 < x["cost_quote"] <= budget]
        opt, _, _ = brute_force_optimum(G, budget, cands)
        ctx = OptContext(SpreadEngine(G, dataset_hash="gap"), G, louvain_partition(G, 1),
                         opt_simulations=4000, opt_seed=7, eval_simulations=4000, eval_seed=8)
        for k, fn in OPTIMIZERS.items():
            S = list(fn(ctx, budget, Filters()).seeds)
            final_gaps[k].append(1 - exact_spread(G, S) / opt)
        ns = load_legacy_namespace(G)
        for fn in PAIRS:
            S = list(ns[fn](float(budget), None)["seeds"])
            assert sum(G.nodes[v]["cost_quote"] for v in S) <= budget + 1e-6
            orig_gaps[fn].append(1 - (exact_spread(G, S) / opt if S else 0.0))
        print(f"instance {inst}: optimum {opt:.3f}", file=sys.stderr, flush=True)
    out = {
        "method": "exhaustive search with exact IC spread; gap = 1 - sigma(S)/sigma(S_opt)",
        "generator": "tests/reference_ic.random_instance(500+i, n=7, m=10); budget = (0.25 + 0.05*(i % 4)) * total cost",
        "final": {k: summarise(g) for k, g in final_gaps.items()},
        "original": {PAIRS[k][1] + " (original " + PAIRS[k][0] + ")": summarise(g) for k, g in orig_gaps.items()},
        "runtime_s": round(time.perf_counter() - t0, 1),
    }
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
