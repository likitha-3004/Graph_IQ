"""
Centrality computations. Every function takes a weighted DiGraph whose edges
carry ``p`` (activation probability, from the engine's p_eff) and ``distance``
(= -ln p), built by ``weighted_graph``.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

import networkx as nx
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import shortest_path

from .config import AnalyticsConfig


def distance_from_probability(p: float, eps: float = 1e-12) -> float:
    """d = -ln p. p = 1 -> eps (an instant, certain hop); p <= 0 -> inf (no path)."""
    if p <= 0:
        return math.inf
    return max(-math.log(p), eps) if p < 1 else eps


def weighted_graph(G: nx.DiGraph, edge_prob: Mapping[Tuple[str, str], float], eps: float = 1e-12) -> nx.DiGraph:
    """Copy of G's structure with p and distance on every edge (p = 0 edges dropped)."""
    H = nx.DiGraph()
    H.add_nodes_from(G.nodes())
    for u, v in G.edges():
        p = float(edge_prob[(u, v)])
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"edge {u}->{v}: probability {p} outside [0, 1]")
        if p > 0:
            H.add_edge(u, v, p=p, distance=distance_from_probability(p, eps))
    return H


def degree_metrics(H: nx.DiGraph) -> Dict[str, Dict[str, float]]:
    n = H.number_of_nodes()
    norm = (n - 1) if n > 1 else 1
    out = {}
    for v in H.nodes():
        indeg, outdeg = H.in_degree(v), H.out_degree(v)
        out[v] = {
            "in_degree": indeg,
            "out_degree": outdeg,
            "total_degree": indeg + outdeg,
            "degree_centrality": (indeg + outdeg) / norm,  # = nx.degree_centrality
            "in_strength": float(sum(d["p"] for _, _, d in H.in_edges(v, data=True))),
            "out_strength": float(sum(d["p"] for _, _, d in H.out_edges(v, data=True))),
        }
    return out


def influence_pagerank(H: nx.DiGraph, cfg: AnalyticsConfig) -> Dict[str, float]:
    """
    PageRank on the endorsement direction (H reversed: follower -> followed),
    weighted by p. Dangling nodes (creators who follow no one) spread their
    rank uniformly (NetworkX default). Values sum to 1.
    """
    if H.number_of_nodes() == 0:
        return {}
    return nx.pagerank(H.reverse(copy=False), alpha=cfg.pagerank_alpha, weight="p",
                       tol=cfg.pagerank_tol, max_iter=cfg.pagerank_max_iter)


def betweenness(H: nx.DiGraph, cfg: AnalyticsConfig, weighted: bool) -> Tuple[Dict[str, float], dict]:
    """
    Directed betweenness along influence paths. Weighted uses distance = -ln p
    (most probable paths). Sampled with k sources (fixed seed) when
    k < n, otherwise exact. normalized=True: divided by (n-1)(n-2).
    """
    n = H.number_of_nodes()
    k = cfg.betweenness_k if cfg.betweenness_k and cfg.betweenness_k < n else None
    vals = nx.betweenness_centrality(H, k=k, normalized=True, weight="distance" if weighted else None,
                                     seed=cfg.betweenness_seed if k else None)
    meta = {"method": "sampled" if k else "exact", "k": k or n, "seed": cfg.betweenness_seed if k else None,
            "path_length": "-ln p (most probable path)" if weighted else "hop count",
            "normalization": "1 / ((n-1)(n-2)), directed"}
    return vals, meta


def out_closeness(H: nx.DiGraph, weighted: bool, chunk: int = 512) -> Dict[str, float]:
    """
    Out-closeness with the Wasserman-Faust correction, computed with SciPy's
    C shortest paths (identical to nx.closeness_centrality(H.reverse(),
    distance=..., wf_improved=True)):
        r = nodes reachable from v (v excluded), s = sum of their distances
        C(v) = (r / s) * (r / (n - 1)),  0 when r = 0
    """
    nodes = list(H.nodes())
    n = len(nodes)
    if n <= 1:
        return {v: 0.0 for v in nodes}
    idx = {v: i for i, v in enumerate(nodes)}
    rows, cols, data = [], [], []
    for u, v, d in H.edges(data=True):
        rows.append(idx[u])
        cols.append(idx[v])
        data.append(d["distance"] if weighted else 1.0)
    A = sp.csr_matrix((data, (rows, cols)), shape=(n, n))
    out = {}
    for start in range(0, n, chunk):
        sources = list(range(start, min(n, start + chunk)))
        D = shortest_path(A, method="D", directed=True, unweighted=not weighted, indices=sources)
        for row, s in zip(D, sources):
            row = row.copy()
            row[s] = np.inf
            finite = np.isfinite(row)
            r = int(finite.sum())
            tot = float(row[finite].sum())
            out[nodes[s]] = (r / tot) * (r / (n - 1)) if r > 0 and tot > 0 else 0.0
    return out


def minmax(values: Mapping[str, float], keys: Optional[Iterable[str]] = None) -> Dict[str, float]:
    keys = list(keys) if keys is not None else list(values)
    arr = np.array([values[k] for k in keys], dtype=float)
    if arr.size == 0:
        return {}
    lo, hi = float(arr.min()), float(arr.max())
    if hi - lo <= 0:
        return {k: 0.0 for k in keys}
    return {k: (values[k] - lo) / (hi - lo) for k in keys}


def standard_competition_rank(values: Mapping[str, float], keys: List[str], descending: bool = True) -> Dict[str, int]:
    """1224 ranking: ties share a rank; ties are broken by id only for ordering."""
    order = sorted(keys, key=lambda k: ((-values[k] if descending else values[k]), k))
    ranks, prev, prev_rank = {}, None, 0
    for pos, k in enumerate(order, 1):
        v = values[k]
        if prev is None or v != prev:
            prev_rank = pos
            prev = v
        ranks[k] = prev_rank
    return ranks
