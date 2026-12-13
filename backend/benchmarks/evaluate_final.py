"""
Final evaluation: what can be measured honestly without ground truth.

    cd backend
    python benchmarks/evaluate_final.py                 # writes benchmarks/results/final_evaluation.json
    python benchmarks/evaluate_final.py --quick         # smaller replicate counts (smoke test)

There are no observed cascades, campaign outcomes or independently labelled creator
rankings for this (synthetic) dataset, so prediction accuracy cannot be measured.
This script measures what can be measured:

  A. Legacy data defect check: correlation of the old random `weight` with the
     interaction attributes (schema-1 CSVs in data/legacy).
  B. Monte Carlo estimation quality: the engine's estimate and 95% CI against an
     independent high-trial reference (tests/reference_ic.py, a literal IC simulator
     that imports no engine code), for several simulation counts and seed sets.
     The original Monte Carlo endpoint's interval is measured the same way.
  C. Original vs final optimizers on the SAME corrected graph and budgets, every
     portfolio scored by the same IC evaluator (1,000 independent worlds, seed 2026,
     plus the independent reference simulator). The original selection code is
     executed verbatim from data/legacy/main_v1.py.
  D. Simple baselines (follower-based and random portfolios) under the same evaluator.
  E. Agreement of conventional creator metrics with model-based single-seed spread.

Every number is a property of the IC model on synthetic data, not of real campaigns.
"""
import argparse
import ast
import heapq
import json
import math
import os
import platform
import random
import statistics
import sys
import time

import networkx as nx
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)
sys.path.insert(0, os.path.join(BACKEND, "tests"))

import community as community_louvain  # noqa: E402  (python-louvain, as in the original code)
from scipy.stats import spearmanr  # noqa: E402

from graphiq_data import load_validated_graph  # noqa: E402
from graphiq_engine import SpreadEngine  # noqa: E402
from graphiq_opt import OPTIMIZERS, Filters, OptContext, louvain_partition  # noqa: E402
from reference_ic import estimate_spread  # noqa: E402

LEGACY_DIR = os.path.join(BACKEND, "data", "legacy")
EVAL_SIMS, EVAL_SEED = 1000, 2026
BUDGETS = (10_000, 50_000, 100_000)
LEGACY_FUNCS = ("_eval_spread", "_build_audit_entry", "_matches_niche", "_run_blii", "_run_celf",
                "_run_graphsage_celf", "_run_community", "_run_temporal_gnn")
# original key -> (original label, final counterpart)
PAIRS = {
    "_run_blii": ("BLII", "blii"),
    "_run_celf": ("CELF (labelled CELF++ in the original)", "celf"),
    "_run_graphsage_celf": ("GraphSAGE + CELF++ (heuristic score, no model)", "prefilter_celf"),
    "_run_community": ("Community Partitioning", "community"),
    "_run_temporal_gnn": ("Temporal GNN-LSTM (heuristic score, no model)", "growth_recency"),
}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ── A. legacy probability defect ───────────────────────────────────────────
def legacy_probability_check() -> dict:
    e = pd.read_csv(os.path.join(LEGACY_DIR, "b2b_edges_v1.csv"))
    cols = [c for c in ("interaction_frequency", "last_interaction", "audience_overlap", "sentiment") if c in e]
    out = {c: round(float(e["weight"].corr(e[c], method="spearman")), 4) for c in cols}
    n = pd.read_csv(os.path.join(LEGACY_DIR, "b2b_nodes_v1.csv"))
    return {"spearman_weight_vs": out, "edges": int(len(e)),
            "weight_range": [float(e["weight"].min()), float(e["weight"].max())],
            "share_cost_exactly_5000": round(float((n["cost_quote"] == 5000).mean()), 4)}


# ── B. Monte Carlo estimation quality ──────────────────────────────────────
def original_mc(G, seeds, num_sim, rng):
    """The original /evaluate/monte-carlo body (literal IC, percentile 'CI'), with an explicit rng."""
    spreads = []
    for _ in range(min(num_sim, 500)):
        active, newly = set(seeds), set(seeds)
        while newly:
            nxt = set()
            for u in newly:
                for v in G.successors(u):
                    if v not in active and rng.random() < G.edges[u, v]["weight"]:
                        nxt.add(v)
            active |= nxt
            newly = nxt
        spreads.append(len(active))
    s = sorted(spreads)
    return statistics.mean(spreads), (s[max(0, int(0.025 * len(s)))], s[min(len(s) - 1, int(0.975 * len(s)))])


def mc_quality(G, E, seed_sets: dict, ref_trials: int, reps: int, counts) -> dict:
    out = {}
    for name, seeds in seed_sets.items():
        t = time.perf_counter()
        ref, ref_se = estimate_spread(G, seeds, ref_trials, seed=99_000_001)
        ref_t = time.perf_counter() - t
        log(f"  reference {name}: {ref:.4f} ± {ref_se:.4f} ({ref_trials} trials, {ref_t:.1f}s)")
        rows = {}
        for R in counts:
            errs, cover, widths, times = [], 0, [], []
            for r in range(reps):
                t = time.perf_counter()
                res = E.expected_spread(seeds, simulations=R, random_seed=10_000 + 97 * r + R)
                times.append(time.perf_counter() - t)
                lo, hi = res.confidence_interval
                errs.append(res.expected_spread - ref)
                widths.append(hi - lo)
                cover += lo <= ref <= hi
            rows[str(R)] = {
                "replicates": reps,
                "mean_error": round(statistics.fmean(errs), 4),
                "mean_abs_error": round(statistics.fmean(abs(x) for x in errs), 4),
                "rmse": round(math.sqrt(statistics.fmean(x * x for x in errs)), 4),
                "relative_rmse_pct": round(100 * math.sqrt(statistics.fmean(x * x for x in errs)) / ref, 3),
                "ci95_coverage_of_reference": round(cover / reps, 3),
                "mean_ci_width": round(statistics.fmean(widths), 4),
                "median_time_s": round(statistics.median(times), 5),
            }
        # original endpoint: capped at 500 trials, unseeded, interval = trial percentiles
        o_err, o_cover, o_w, o_vals = [], 0, [], []
        for r in range(reps):
            m, (lo, hi) = original_mc(G, seeds, 500, random.Random(55_000 + r))
            o_err.append(m - ref)
            o_w.append(hi - lo)
            o_cover += lo <= ref <= hi
            o_vals.append(m)
        rows["original_endpoint_500"] = {
            "replicates": reps,
            "mean_abs_error": round(statistics.fmean(abs(x) for x in o_err), 4),
            "rmse": round(math.sqrt(statistics.fmean(x * x for x in o_err)), 4),
            "interval_is": "2.5th-97.5th percentile of individual trials (not a CI of the mean)",
            "interval_coverage_of_reference": round(o_cover / reps, 3),
            "mean_interval_width": round(statistics.fmean(o_w), 4),
            "spread_of_repeated_calls_sd": round(statistics.pstdev(o_vals), 4),
            "note": "the original call used the global unseeded `random`, so repeated identical calls differ",
        }
        out[name] = {"seeds": len(seeds), "reference": round(ref, 4), "reference_se": round(ref_se, 4),
                     "reference_trials": ref_trials, "by_simulation_count": rows}
    return out


# ── C. original selection code, executed verbatim ──────────────────────────
def load_legacy_namespace(G) -> dict:
    src = open(os.path.join(LEGACY_DIR, "main_v1.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in LEGACY_FUNCS]
    assert {f.name for f in fns} == set(LEGACY_FUNCS), "legacy functions not found"
    mod = ast.Module(body=fns, type_ignores=[])
    from typing import List, Optional
    ns = {"G": G, "redis_client": None, "heapq": heapq, "math": math, "Optional": Optional, "List": List}
    # globals the original computed in load_graph_data(): forward PageRank and an
    # (originally unseeded) Louvain partition; seeded here so the run is reproducible
    ns["pagerank_scores"] = nx.pagerank(G, weight="weight", max_iter=200, tol=1.0e-4)
    ns["max_followers_val"] = max((G.nodes[n]["followers"] for n in G.nodes()), default=1)
    ns["partition_map"] = community_louvain.best_partition(G.to_undirected(), random_state=42)
    exec(compile(mod, "main_v1.py", "exec"), ns)
    return ns


def score(E, G, seeds, ref_trials):
    if not seeds:
        return {"expected_spread": 0.0, "ci95": [0, 0], "reference": 0.0}
    r = E.expected_spread(seeds, simulations=EVAL_SIMS, random_seed=EVAL_SEED)
    ref, se = estimate_spread(G, seeds, ref_trials, seed=31_337) if ref_trials else (None, None)
    return {"expected_spread": round(r.expected_spread, 4),
            "ci95": [round(x, 4) for x in r.confidence_interval],
            "reference": None if ref is None else round(ref, 4),
            "reference_se": None if se is None else round(se, 4)}


def original_vs_final(G, E, ctx, ref_trials) -> dict:
    ns = load_legacy_namespace(G)
    out = {}
    for B in BUDGETS:
        rows = {}
        for fn, (label, final_key) in PAIRS.items():
            t = time.perf_counter()
            r = ns[fn](float(B), None)
            dt = time.perf_counter() - t
            seeds = list(r["seeds"])
            assert len(seeds) == len(set(seeds)) and r["total_spent"] <= B + 1e-6
            orig = {"label": label, "seeds": len(seeds), "total_cost": round(r["total_spent"], 2),
                    "budget_utilisation_pct": round(100 * r["total_spent"] / B, 2),
                    "reported_metric_follower_sum": int(r["total_reach"]), "runtime_s": round(dt, 3),
                    **score(E, G, seeds, ref_trials)}
            t = time.perf_counter()
            fr = OPTIMIZERS[final_key](ctx, float(B), Filters())
            fdt = time.perf_counter() - t
            fin = {"label": fr.name, "classification": fr.classification, "seeds": len(fr.seeds),
                   "total_cost": round(fr.total_cost, 2),
                   "budget_utilisation_pct": round(100 * fr.total_cost / B, 2),
                   "runtime_s": round(fdt, 3), **score(E, G, list(fr.seeds), ref_trials)}
            base = orig["expected_spread"]
            rows[final_key] = {
                "original": orig, "final": fin,
                "spread_improvement_pct": round(100 * (fin["expected_spread"] - base) / base, 2) if base else None,
                "runtime_change_pct": round(100 * (fdt - dt) / dt, 2) if dt else None,
            }
            log(f"  B={B} {final_key}: original σ={base:.2f} ({dt:.1f}s) → final σ={fin['expected_spread']:.2f} ({fdt:.2f}s)")
        out[str(B)] = rows
    return out


# ── D. naive baselines ─────────────────────────────────────────────────────
def fill(order, G, B):
    S, spent = [], 0.0
    for v in order:
        c = G.nodes[v]["cost_quote"]
        if spent + c <= B:
            S.append(v)
            spent += c
    return S, spent


def baselines(G, E, ctx, reps) -> dict:
    act = [v for v, a in G.nodes(data=True) if a["account_active"]]
    out = {}
    for B in BUDGETS:
        rows = {}
        by_f = sorted(act, key=lambda v: (-G.nodes[v]["followers"], v))
        by_fc = sorted(act, key=lambda v: (-G.nodes[v]["followers"] / G.nodes[v]["cost_quote"], v))
        for name, order in (("top_followers", by_f), ("followers_per_rupee", by_fc)):
            S, spent = fill(order, G, B)
            r = E.expected_spread(S, simulations=EVAL_SIMS, random_seed=EVAL_SEED)
            rows[name] = {"seeds": len(S), "total_cost": round(spent, 2),
                          "follower_sum": int(sum(G.nodes[v]["followers"] for v in S)),
                          "expected_spread": round(r.expected_spread, 4)}
        vals = []
        for i in range(reps):
            order = act[:]
            random.Random(700 + i).shuffle(order)
            S, _ = fill(order, G, B)
            vals.append(E.expected_spread(S, simulations=EVAL_SIMS, random_seed=EVAL_SEED).expected_spread)
        rows["random_feasible"] = {"replicates": reps, "mean_expected_spread": round(statistics.fmean(vals), 4),
                                   "sd": round(statistics.pstdev(vals), 4), "max": round(max(vals), 4)}
        fr = OPTIMIZERS["celf"](ctx, float(B), Filters())
        r = E.expected_spread(list(fr.seeds), simulations=EVAL_SIMS, random_seed=EVAL_SEED)
        rows["celf_final"] = {"seeds": len(fr.seeds), "total_cost": round(fr.total_cost, 2),
                              "follower_sum": int(sum(G.nodes[v]["followers"] for v in fr.seeds)),
                              "expected_spread": round(r.expected_spread, 4)}
        out[str(B)] = rows
    return out


# ── E. conventional metrics vs single-seed spread ──────────────────────────
def metric_agreement(G, E) -> dict:
    ids = E.cg.ids
    st = E.coverage(EVAL_SIMS, EVAL_SEED)
    sigma1 = np.asarray(st.gains(list(range(len(ids)))), dtype=float)
    fol = np.array([G.nodes[v]["followers"] for v in ids], float)
    eng = np.array([G.nodes[v]["engagement_rate"] for v in ids], float)
    outd = np.array([G.out_degree(v) for v in ids], float)
    pr_fwd = nx.pagerank(G, weight="influence_probability")
    pr_rev = nx.pagerank(G.reverse(copy=True), weight="influence_probability", tol=1e-10, max_iter=500)
    metrics = {"followers": fol, "engagement_rate": eng, "followers_x_engagement": fol * eng,
               "out_degree": outd,
               "pagerank_stored_direction (original)": np.array([pr_fwd[v] for v in ids]),
               "pagerank_reversed (final)": np.array([pr_rev[v] for v in ids])}
    top = set(np.argsort(-sigma1, kind="stable")[:50].tolist())
    res = {}
    for k, m in metrics.items():
        rho = spearmanr(m, sigma1).correlation
        mt = set(np.argsort(-m, kind="stable")[:50].tolist())
        res[k] = {"spearman_with_sigma_singleton": round(float(rho), 4),
                  "overlap_top50_with_sigma_top50": round(len(mt & top) / 50, 3)}
    return {"reference": f"sigma({{v}}) on {EVAL_SIMS} worlds, seed {EVAL_SEED} (model-based, not ground truth)",
            "metrics": res}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "results", "final_evaluation.json"))
    a = ap.parse_args()
    reps, ref_trials, opt_ref = (5, 20_000, 0) if a.quick else (30, 100_000, 20_000)

    t0 = time.perf_counter()
    b = load_validated_graph(BACKEND)
    G = b.graph
    E = SpreadEngine(G, dataset_hash=b.fingerprint)
    ctx = OptContext(E, G, louvain_partition(G, 42))
    ctx.features()
    result = {"dataset_version": b.metadata().get("dataset_version"), "fingerprint": b.fingerprint,
              "environment": {"python": platform.python_version(), "machine": platform.machine(),
                              "cpu_count": os.cpu_count(), "numpy": np.__version__, "networkx": nx.__version__},
              "configuration": {"eval_simulations": EVAL_SIMS, "eval_seed": EVAL_SEED, "budgets_inr": BUDGETS,
                                "mc_replicates": reps, "mc_reference_trials": ref_trials,
                                "optimizer_reference_trials": opt_ref}}

    log("A. legacy probability check")
    result["A_legacy_probability"] = legacy_probability_check()

    log("B. Monte Carlo estimation quality")
    celf50 = list(OPTIMIZERS["celf"](ctx, 50_000.0, Filters()).seeds)
    top10 = sorted(G.nodes, key=lambda v: (-G.out_degree(v), v))[:10]
    rnd = random.Random(4).sample(sorted(G.nodes), 50)
    result["B_monte_carlo"] = mc_quality(
        G, E, {"celf_portfolio_50k": celf50, "top10_out_degree": top10, "top1_out_degree": top10[:1],
               "random50": rnd}, ref_trials, reps, (100, 200, 500, 1000, 5000))

    log("C. original vs final optimizers")
    result["C_original_vs_final"] = original_vs_final(G, E, ctx, opt_ref)

    log("D. baselines")
    result["D_baselines"] = baselines(G, E, ctx, reps)

    log("E. metric agreement")
    result["E_metric_agreement"] = metric_agreement(G, E)

    result["total_runtime_s"] = round(time.perf_counter() - t0, 1)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(result, f, indent=2)
    log(f"wrote {a.out} in {result['total_runtime_s']} s")


if __name__ == "__main__":
    main()
