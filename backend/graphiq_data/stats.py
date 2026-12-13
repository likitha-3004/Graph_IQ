"""Reusable graph statistics service (used by the API, the CLI and tests)."""
from __future__ import annotations

import random
from collections import Counter
from typing import Iterable

import networkx as nx
import numpy as np


def _summary(values: Iterable[float]) -> dict:
    a = np.asarray(list(values), dtype=float)
    if a.size == 0:
        return {}
    q = np.quantile(a, [0, 0.25, 0.5, 0.75, 1.0])
    return {
        "mean": round(float(a.mean()), 6),
        "std": round(float(a.std()), 6),
        "min": round(float(q[0]), 6),
        "p25": round(float(q[1]), 6),
        "median": round(float(q[2]), 6),
        "p75": round(float(q[3]), 6),
        "max": round(float(q[4]), 6),
    }


def _degree_histogram(degrees: list, cap: int = 20) -> dict:
    c = Counter(min(d, cap) for d in degrees)
    return {(f"{k}+" if k == cap else str(k)): c[k] for k in sorted(c)}


def compute_graph_stats(
    G: nx.DiGraph,
    prob_attr: str = "influence_probability",
    cost_attr: str = "cost_quote",
    group_attrs: tuple = ("industry", "niche", "platform"),
) -> dict:
    n, m = G.number_of_nodes(), G.number_of_edges()
    indeg = [d for _, d in G.in_degree()]
    outdeg = [d for _, d in G.out_degree()]
    wcc = sorted((len(c) for c in nx.weakly_connected_components(G)), reverse=True)
    scc = sorted((len(c) for c in nx.strongly_connected_components(G)), reverse=True)
    pos = {node: i for i, node in enumerate(G.nodes())}
    low_to_high = (sum(1 for u, v in G.edges() if pos[u] < pos[v]) / m) if m else 0.0
    probs = [d.get(prob_attr) for _, _, d in G.edges(data=True) if d.get(prob_attr) is not None]
    costs = [d.get(cost_attr) for _, d in G.nodes(data=True) if d.get(cost_attr) is not None]
    min_cost = min(costs) if costs else None
    stats = {
        "num_nodes": n,
        "num_edges": m,
        "density": round(nx.density(G), 8) if n > 1 else 0.0,
        "reciprocity": round(nx.reciprocity(G), 6) if m else 0.0,
        "is_dag": bool(nx.is_directed_acyclic_graph(G)) if m else True,
        "share_edges_low_to_high_id": round(low_to_high, 6),
        "isolated_nodes": nx.number_of_isolates(G),
        "in_degree": {**_summary(indeg), "histogram": _degree_histogram(indeg)},
        "out_degree": {**_summary(outdeg), "histogram": _degree_histogram(outdeg), "zero": outdeg.count(0)},
        "weakly_connected_components": {"count": len(wcc), "largest": wcc[0] if wcc else 0,
                                        "largest_share": round(wcc[0] / n, 6) if n else 0.0},
        "strongly_connected_components": {"count": len(scc), "largest": scc[0] if scc else 0,
                                          "largest_share": round(scc[0] / n, 6) if n else 0.0},
        "edge_probability": _summary(probs),
        "cost": {**_summary(costs),
                 "share_at_minimum": round(costs.count(min_cost) / len(costs), 6) if costs else None},
    }
    for attr in group_attrs:
        vals = [d.get(attr) for _, d in G.nodes(data=True) if d.get(attr) is not None]
        if vals:
            stats[f"{attr}_distribution"] = dict(Counter(vals).most_common())
    return stats


def ic_spread(G: nx.DiGraph, seeds: list, prob_attr: str, runs: int = 200, rng_seed: int = 0) -> dict:
    """Independent Cascade Monte Carlo (seeded, reproducible)."""
    rnd = random.Random(rng_seed)
    seeds = [s for s in seeds if s in G]
    sizes = []
    for _ in range(runs):
        active = set(seeds)
        frontier = list(seeds)
        while frontier:
            nxt = []
            for u in frontier:
                for v, d in G[u].items():
                    if v not in active and rnd.random() < d[prob_attr]:
                        active.add(v)
                        nxt.append(v)
            frontier = nxt
        sizes.append(len(active))
    a = np.array(sizes, dtype=float)
    return {"seeds": len(seeds), "runs": runs, "mean": round(float(a.mean()), 3),
            "max": int(a.max()), "share_of_graph": round(float(a.mean()) / G.number_of_nodes(), 6)}


def calibration_report(G: nx.DiGraph, prob_attr: str = "influence_probability",
                       top_k: int = 10, runs: int = 200, rng_seed: int = 0) -> dict:
    """
    Empirical check of the probability calibration: cascade sizes from the
    single most-followed creator, the top-k by out-degree together, and k
    random creators. If one seed reaches most of the graph, probabilities are
    too high for budgeted selection to matter.
    """
    by_out = sorted(G.nodes(), key=lambda x: G.out_degree(x), reverse=True)
    rnd = random.Random(rng_seed)
    nodes = list(G.nodes())
    random_k = rnd.sample(nodes, min(top_k, len(nodes)))
    return {
        "top_hub_single": {"node": by_out[0], "out_degree": G.out_degree(by_out[0]),
                           **ic_spread(G, by_out[:1], prob_attr, runs, rng_seed)},
        "top_k_by_out_degree": ic_spread(G, by_out[:top_k], prob_attr, runs, rng_seed),
        "random_k": ic_spread(G, random_k, prob_attr, runs, rng_seed),
    }
