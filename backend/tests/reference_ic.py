"""
Independent reference implementations for Phase 9 validation.

Nothing here imports graphiq_engine, graphiq_opt or graphiq_analytics: every
value is recomputed from the NetworkX graph with plain Python, so a test that
compares production code against these functions is not comparing the code
with itself.

  exact_spread        sigma(S) by full enumeration of live-edge outcomes
                      (each edge live independently with its probability;
                      sigma = sum over outcomes of Pr(outcome) * |reach(S)|).
  simulate_ic         one literal Independent Cascade trial, instrumented to
                      count activations and edge attempts.
  estimate_spread     plain Monte Carlo mean and standard error of simulate_ic.
  brute_force_optimum the best feasible portfolio by exhaustive search, scored
                      with exact_spread; returns every portfolio that ties.
  pagerank_power      PageRank by explicit power iteration with uniform
                      teleport and uniform dangling redistribution.
  modularity          Newman modularity from its definition.
"""
from __future__ import annotations

import itertools
import math
import random
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

import networkx as nx

P = "influence_probability"


# ── Independent Cascade ────────────────────────────────────────────────────
def exact_spread(G: nx.DiGraph, seeds: Iterable[str], attr: str = P, max_edges: int = 16) -> float:
    seeds = list(dict.fromkeys(seeds))
    if not seeds:
        return 0.0
    edges = [(u, v, float(d[attr])) for u, v, d in G.edges(data=True)]
    # Edges with p = 1 are always live and p = 0 never: only enumerate the rest.
    certain = [(u, v) for u, v, p in edges if p >= 1.0]
    uncertain = [(u, v, p) for u, v, p in edges if 0.0 < p < 1.0]
    if len(uncertain) > max_edges:
        raise ValueError(f"{len(uncertain)} uncertain edges; enumeration limited to {max_edges}")
    total = 0.0
    for mask in itertools.product((0, 1), repeat=len(uncertain)):
        pr = 1.0
        live = nx.DiGraph()
        live.add_nodes_from(G.nodes())
        live.add_edges_from(certain)
        for bit, (u, v, p) in zip(mask, uncertain):
            if bit:
                pr *= p
                live.add_edge(u, v)
            else:
                pr *= 1.0 - p
        reached: Set[str] = set(seeds)
        for s in seeds:
            reached |= nx.descendants(live, s)
        total += pr * len(reached)
    return total


def simulate_ic(G: nx.DiGraph, seeds: Sequence[str], rng: random.Random, attr: str = P) -> Tuple[Set[str], Dict[str, int], int]:
    """One IC trial. Returns (active set, activation count per node, edge attempts).

    Textbook rule: when a node becomes active it gets exactly one chance to
    activate each currently inactive out-neighbour, with that edge's probability.
    """
    active: Set[str] = set()
    activations: Dict[str, int] = {}
    for s in dict.fromkeys(seeds):
        active.add(s)
        activations[s] = activations.get(s, 0) + 1
    frontier = list(dict.fromkeys(seeds))
    attempts = 0
    while frontier:
        new = []
        for u in frontier:
            for v in G.successors(u):
                if v in active:
                    continue
                attempts += 1
                if rng.random() < float(G[u][v][attr]):
                    active.add(v)
                    activations[v] = activations.get(v, 0) + 1
                    new.append(v)
        frontier = new
    return active, activations, attempts


def estimate_spread(G: nx.DiGraph, seeds: Sequence[str], trials: int, seed: int, attr: str = P) -> Tuple[float, float]:
    rng = random.Random(seed)
    sizes = [len(simulate_ic(G, seeds, rng, attr)[0]) for _ in range(trials)]
    mean = sum(sizes) / trials
    var = sum((x - mean) ** 2 for x in sizes) / (trials - 1) if trials > 1 else 0.0
    return mean, math.sqrt(var / trials)


# ── Optimisation ───────────────────────────────────────────────────────────
def feasible_portfolios(costs: Dict[str, float], budget: float, candidates: Sequence[str]):
    for r in range(1, len(candidates) + 1):
        for S in itertools.combinations(sorted(candidates), r):
            if sum(costs[v] for v in S) <= budget + 1e-9:
                yield S


def brute_force_optimum(G: nx.DiGraph, budget: float, candidates: Sequence[str], attr: str = P,
                        rel_tol: float = 1e-9) -> Tuple[float, List[Tuple[str, ...]], int]:
    """(optimal exact spread, every optimal portfolio, number of feasible portfolios)."""
    costs = {v: float(G.nodes[v]["cost_quote"]) for v in candidates}
    best, winners, count = 0.0, [], 0
    cache: Dict[Tuple[str, ...], float] = {}
    for S in feasible_portfolios(costs, budget, candidates):
        count += 1
        val = cache.setdefault(S, exact_spread(G, S, attr))
        if val > best * (1 + rel_tol) + 1e-12:
            best, winners = val, [S]
        elif abs(val - best) <= max(rel_tol * best, 1e-12):
            winners.append(S)
    return best, winners, count


# ── Analytics references ───────────────────────────────────────────────────
def pagerank_power(edges: Dict[Tuple[str, str], float], nodes: Sequence[str], alpha: float = 0.85,
                   tol: float = 1e-14, max_iter: int = 10_000) -> Dict[str, float]:
    """PageRank where edges[(u, v)] = w means u passes rank to v in proportion to w."""
    n = len(nodes)
    out_w: Dict[str, float] = {u: 0.0 for u in nodes}
    for (u, _), w in edges.items():
        out_w[u] += w
    x = {v: 1.0 / n for v in nodes}
    for _ in range(max_iter):
        dangling = sum(x[u] for u in nodes if out_w[u] == 0)
        nxt = {v: (1 - alpha) / n + alpha * dangling / n for v in nodes}
        for (u, v), w in edges.items():
            nxt[v] += alpha * x[u] * w / out_w[u]
        err = sum(abs(nxt[v] - x[v]) for v in nodes)
        x = nxt
        if err < tol:
            break
    return x


def modularity(U: nx.Graph, partition: Dict[str, int], weight: str = "weight") -> float:
    """Q = sum_c [ L_c / m - (d_c / 2m)^2 ] with weighted edges."""
    m = sum(d.get(weight, 1.0) for _, _, d in U.edges(data=True))
    if m == 0:
        return 0.0
    inside: Dict[int, float] = {}
    degree: Dict[int, float] = {}
    for u, v, d in U.edges(data=True):
        w = d.get(weight, 1.0)
        cu, cv = partition[u], partition[v]
        degree[cu] = degree.get(cu, 0.0) + w
        degree[cv] = degree.get(cv, 0.0) + w
        if cu == cv:
            inside[cu] = inside.get(cu, 0.0) + w
    return sum(inside.get(c, 0.0) / m - (degree[c] / (2 * m)) ** 2 for c in degree)


# ── Random small instances ─────────────────────────────────────────────────
def random_instance(seed: int, n: int = 7, m: int = 11, cost_range=(1000.0, 6000.0),
                    p_range=(0.05, 0.9), inactive: int = 1) -> nx.DiGraph:
    """Deterministic small directed graph with optimizer attributes."""
    rng = random.Random(seed)
    G = nx.DiGraph()
    ids = [f"n{i}" for i in range(n)]
    off = set(rng.sample(ids, inactive)) if inactive else set()
    for v in ids:
        G.add_node(v, cost_quote=round(rng.uniform(*cost_range), 2), account_active=v not in off,
                   niche="Generative AI" if rng.random() < 0.5 else "Payments",
                   industry="Artificial Intelligence & Data", followers=rng.randint(100, 50_000),
                   engagement_rate=round(rng.uniform(0.01, 0.1), 3),
                   growth_percentage=round(rng.uniform(-20, 40), 2))
    pairs = [(u, v) for u in ids for v in ids if u != v]
    for u, v in rng.sample(pairs, m):
        G.add_edge(u, v, **{P: round(rng.uniform(*p_range), 3), "last_interaction": rng.randint(1, 90),
                            "audience_overlap": round(rng.uniform(0, 0.6), 2)})
    return G
