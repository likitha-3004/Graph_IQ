"""
Optimizer validation and performance report.

    python benchmarks/validate_optimizers.py

Part 1: overlapping-audience fixture (9 creators, unequal costs, 1 inactive).
        Each algorithm vs the exhaustive optimum, using the EXACT sigma
        (enumeration of every live-edge outcome).
Part 2: the 4,500-creator dataset at several budgets, through the common
        comparison service (same optimizer and evaluation worlds for all).
"""
import itertools
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tests"))

from graphiq_data import load_validated_graph  # noqa: E402
from graphiq_engine import SpreadEngine  # noqa: E402
from graphiq_opt import OPTIMIZERS, Filters, OptContext, compare, louvain_partition  # noqa: E402
from test_optimizers import OVERLAP_EDGES, OVERLAP_NODES, ctx_for, make_graph  # noqa: E402


def fixture_report():
    ctx = ctx_for(make_graph(OVERLAP_EDGES, OVERLAP_NODES))
    ids = ctx.engine.cg.ids
    print("## Fixture: 9 creators, overlapping audiences, unequal costs (exact sigma)\n")
    print("| Budget | Optimum (exact) | Algorithm | Seeds | Cost | sigma (exact) | Gap | Runtime |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for budget in (350, 600, 900, 1200, 2000):
        cands = ctx.eligible(Filters(), budget)
        best, opt = (), 0.0
        for r in range(1, len(cands) + 1):
            for S in itertools.combinations(cands, r):
                if sum(ctx.cost(i) for i in S) <= budget:
                    v = ctx.engine.exact_expected_spread([ids[i] for i in S])
                    if v > opt:
                        best, opt = S, v
        for key, fn in OPTIMIZERS.items():
            t = time.perf_counter()
            res = fn(ctx, budget, Filters())
            dt = time.perf_counter() - t
            val = ctx.engine.exact_expected_spread(res.seeds) if res.seeds else 0.0
            gap = (opt - val) / opt * 100 if opt else 0.0
            print(f"| {budget} | {opt:.3f} ({','.join(ids[i] for i in best)}) | {res.name} | {','.join(res.seeds)} | "
                  f"{res.total_cost:.0f} | {val:.3f} | {gap:.1f}% | {dt * 1000:.1f} ms |")


def full_report():
    b = load_validated_graph(os.path.dirname(HERE))
    E = SpreadEngine(b.graph, dataset_hash=b.fingerprint)
    ctx = OptContext(E, b.graph, louvain_partition(b.graph, 42))
    ctx.features()
    print("\n## 4,500 creators: common comparison (evaluation: 1,000 independent worlds)\n")
    print("| Budget (INR) | Algorithm | Class | Seeds | Cost | sigma (95% CI) | % of network | INR per activated | Time | Gain evals |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for budget in (10000, 50000, 150000):
        out = compare(ctx, budget, Filters())
        for k in out["ranking_by_expected_spread"]:
            r = out["results"][k]
            ci = r["spread"]["confidence_interval"]
            print(f"| {budget:,} | {r['algorithm']} | {r['classification']} | {r['seeds_selected_count']} | "
                  f"{r['total_cost']:,.0f} | {r['expected_spread']:.2f} ({ci[0]:.2f}-{ci[1]:.2f}) | "
                  f"{r['spread_percentage']:.2f}% | {r['cost_per_activated_node']:.0f} | "
                  f"{r['execution_time_s']:.2f} s | {r['gain_evaluations']:,} |")


if __name__ == "__main__":
    fixture_report()
    full_report()
