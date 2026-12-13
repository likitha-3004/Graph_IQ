"""
Phase 10 performance benchmark: every stage of startup, each algorithm, and the
two pre-optimisation CELF baselines, on the committed 4,500-node dataset and on
a generated larger graph. Accuracy is reported next to runtime wherever an
optimisation could change a result.

    python benchmarks/bench_phase10.py                  # 4,500-node dataset
    python benchmarks/bench_phase10.py --large 20000    # also a 20,000-node graph
    python benchmarks/bench_phase10.py --out results/x.json

Timings are wall-clock seconds on one process (median of --repeat runs where
noted). Nothing here reads or writes the user database or Redis.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import statistics
import sys
import tempfile
import time

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

import numpy as np  # noqa: E402

from graphiq_analytics import AnalyticsConfig, AnalyticsStore  # noqa: E402
from graphiq_data import GenerationConfig, build_graph, generate_dataset, load_validated_graph  # noqa: E402
from graphiq_data.io import read_frames  # noqa: E402
from graphiq_engine import SpreadEngine  # noqa: E402
from graphiq_opt import OPTIMIZERS, Filters, OptContext, compare  # noqa: E402

OPT_SIMS, OPT_SEED, EVAL_SIMS, EVAL_SEED = 200, 101, 1000, 2026


def timed(fn, *a, **k):
    t = time.perf_counter()
    out = fn(*a, **k)
    return out, time.perf_counter() - t


def median_time(fn, repeat):
    ts = []
    out = None
    for _ in range(repeat):
        out, t = timed(fn)
        ts.append(t)
    return out, statistics.median(ts)


def startup_stages(data_dir=None, bundle=None, metrics_cache_dir=None):
    """Replicates services.bootstrap.init_graph stage by stage."""
    r = {}
    if bundle is None:
        (_, _), r["csv_read_s"] = timed(read_frames, data_dir)
        bundle, r["load_validate_build_s"] = timed(load_validated_graph, data_dir, False)
    G = bundle.graph
    nodes, edges = bundle.nodes, bundle.edges
    _, r["graph_construction_s"] = timed(build_graph, nodes, edges)
    engine, r["spread_engine_compile_s"] = timed(SpreadEngine, G, None, bundle.fingerprint)
    cg = engine.cg
    edge_prob = {(cg.ids[u], cg.ids[v]): p for u, v, p in zip(cg.src.tolist(), cg.dst.tolist(), cg.prob.tolist())}
    singleton, r["singleton_spread_all_nodes_s"] = timed(
        lambda: engine.coverage(OPT_SIMS, OPT_SEED).gains(list(range(cg.n))))
    store, r["analytics_total_s"] = timed(
        AnalyticsStore, G, edge_prob, AnalyticsConfig(), bundle.dataset_version,
        {cg.ids[i]: float(g) for i, g in enumerate(singleton.tolist())})
    r.update({f"analytics_{k}_s": v for k, v in store.timings.items() if k != "total"})
    return r, bundle, engine, store


def legacy_eval_spread(G, seeds):
    """The original _eval_spread (main_v1.py): a full pass over every edge, NOT Independent Cascade."""
    seeds = set(seeds)
    s = 0.0
    for u in G.nodes():
        for v in G.successors(u):
            d = G[u][v]
            s += d["influence_probability"] * (1.0 - 0.5 * d.get("audience_overlap", 0.0)) * (0.0 if v in seeds else 1.0)
    return s


def celf_baselines(G, engine, budget, sample):
    """First pass of CELF (one gain per eligible candidate) the old ways, timed on `sample`
    candidates and extrapolated to all eligible ones."""
    elig = [v for v, a in G.nodes(data=True) if a.get("account_active") and 0 < a.get("cost_quote", 0) <= budget]
    rng = random.Random(1)
    sub = rng.sample(elig, min(sample, len(elig)))
    base = legacy_eval_spread(G, [])
    _, t_legacy = timed(lambda: [legacy_eval_spread(G, [v]) - base for v in sub])
    # same IC objective, no common worlds or vectorisation: fresh frontier simulations per gain
    _, t_naive = timed(lambda: [engine.reference_estimate([v], OPT_SIMS, OPT_SEED).expected_spread for v in sub])
    # current implementation: all gains at once on shared live-edge worlds
    state = engine.coverage(OPT_SIMS, OPT_SEED)
    idx = engine.cg.to_index(elig)
    _, t_now = timed(state.gains, idx)
    k = len(elig) / len(sub)
    return {"eligible_candidates": len(elig), "timed_sample": len(sub),
            "legacy_edge_sum_first_pass_s_extrapolated": t_legacy * k,
            "naive_ic_frontier_first_pass_s_extrapolated": t_naive * k,
            "current_live_edge_first_pass_s_measured": t_now}


def monte_carlo(engine, seeds, repeat):
    out = {}
    engine._worlds.clear()
    r, out["vectorised_cold_500_s"] = timed(engine.expected_spread, seeds, 500, 7, use_cache=False)
    _, out["vectorised_warm_500_s"] = median_time(lambda: engine.expected_spread(seeds, 500, 7, use_cache=False), repeat)
    ref, out["reference_frontier_500_s"] = timed(engine.reference_estimate, seeds, 500, 7)
    se = math.hypot(r.standard_error, ref.standard_error)
    out.update({"vectorised_mean": r.expected_spread, "reference_mean": ref.expected_spread,
                "difference": r.expected_spread - ref.expected_spread, "combined_se": se,
                "agree_within_4se": abs(r.expected_spread - ref.expected_spread) <= 4 * se,
                "speedup_warm": out["reference_frontier_500_s"] / max(out["vectorised_warm_500_s"], 1e-9)})
    return out


def optimizers(ctx, budget, repeat, keys):
    out = {}
    for k in keys:
        res, t = median_time(lambda: OPTIMIZERS[k](ctx, budget, Filters()), repeat)
        ev = ctx.engine.expected_spread(res.seeds, EVAL_SIMS, EVAL_SEED, use_cache=False)
        out[k] = {"runtime_s": t, "seeds": len(res.seeds), "expected_spread": ev.expected_spread,
                  "gain_evaluations": res.gain_evaluations}
    return out


def run(bundle_or_dir, label, repeat, budget, large=False):
    if isinstance(bundle_or_dir, str):
        stages, bundle, engine, store = startup_stages(data_dir=bundle_or_dir)
    else:
        stages, bundle, engine, store = startup_stages(bundle=bundle_or_dir)
    G = bundle.graph
    ctx = OptContext(engine, G, store.partition, opt_simulations=OPT_SIMS, opt_seed=OPT_SEED,
                     eval_simulations=EVAL_SIMS, eval_seed=EVAL_SEED)
    ctx.features()
    res = {"label": label, "nodes": G.number_of_nodes(), "edges": G.number_of_edges(), "startup": stages}
    keys = ["blii", "celf", "celf_pp", "community", "prefilter_celf", "growth_recency"] + ([] if large else ["greedy"])
    res["optimizers_at_budget"] = {"budget": budget, "results": optimizers(ctx, budget, repeat, keys)}
    seeds = OPTIMIZERS["celf"](ctx, budget, Filters()).seeds
    res["monte_carlo_celf_portfolio"] = {"seeds": len(seeds), **monte_carlo(engine, seeds, repeat)}
    if not large:
        _, res["compare_all_seven_s"] = timed(compare, ctx, budget, Filters())
        res["celf_first_pass_baselines"] = celf_baselines(G, engine, budget, sample=300)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--large", type=int, default=0, help="also benchmark a generated graph with this many nodes")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--budget", type=float, default=50_000)
    ap.add_argument("--out", default=os.path.join(BACKEND, "benchmarks", "results", "phase10.json"))
    a = ap.parse_args()
    report = {"machine": {"python": platform.python_version(), "platform": platform.platform(),
                          "cpus": os.cpu_count()}, "runs": []}
    t0 = time.perf_counter()
    report["runs"].append(run(BACKEND, "committed dataset", a.repeat, a.budget))
    if a.large:
        nodes, edges = generate_dataset(GenerationConfig(seed=42, n_nodes=a.large))
        from graphiq_data import DatasetBundle, validate_dataset
        G = build_graph(nodes, edges)
        b = DatasetBundle(G, nodes, edges, validate_dataset(nodes, edges, None, G), None, f"generated-{a.large}", False, None)
        report["runs"].append(run(b, f"generated {a.large}-node graph", 1, a.budget, large=True))
    report["total_benchmark_s"] = time.perf_counter() - t0
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(report, f, indent=2, default=float)
    print(json.dumps(report, indent=2, default=float))


if __name__ == "__main__":
    main()
