"""
Deterministic Louvain community detection (python-louvain) on the
undirected projection of the influence graph.

Undirected weight w{u,v} = p(u,v) + p(v,u) when weighted (a reciprocal pair
counts both directions), or 1 per connected pair when unweighted. The fixed
random seed and resolution make the partition reproducible for a given graph
and configuration; GraphIQ computes it once and shares it with the dashboard,
analytics and optimizers.

Communities get numeric ids only. Descriptive metadata (sizes, industry,
niche and platform composition) is computed from member attributes; no
names are invented.
"""
from __future__ import annotations

from collections import Counter
from typing import Dict, Optional

import community as community_louvain
import networkx as nx


def undirected_projection(H: nx.DiGraph, weighted: bool = True) -> nx.Graph:
    U = nx.Graph()
    U.add_nodes_from(H.nodes())
    for u, v, d in H.edges(data=True):
        w = d.get("p", 1.0) if weighted else 1.0
        if U.has_edge(u, v):
            if weighted:
                U[u][v]["weight"] += w
        else:
            U.add_edge(u, v, weight=w)
    return U


def detect_communities(H: nx.DiGraph, seed: int = 42, resolution: float = 1.0, weighted: bool = True) -> dict:
    U = undirected_projection(H, weighted)
    if U.number_of_edges() == 0:
        partition = {v: i for i, v in enumerate(sorted(U.nodes()))}
        modularity = 0.0
    else:
        raw = community_louvain.best_partition(U, weight="weight", resolution=resolution, random_state=seed)
        # relabel ids by (size desc, smallest member id) so ids are stable and meaningful-free
        groups: Dict[int, list] = {}
        for v, c in raw.items():
            groups.setdefault(c, []).append(v)
        order = sorted(groups.values(), key=lambda m: (-len(m), min(m)))
        partition = {v: new for new, members in enumerate(order) for v in members}
        modularity = community_louvain.modularity(partition, U, weight="weight")
    return {"partition": partition, "modularity": float(modularity), "undirected": U,
            "seed": seed, "resolution": resolution, "weighted": weighted}


def community_summaries(G: nx.DiGraph, partition: Dict[str, int], top: int = 3,
                        only: Optional[int] = None) -> Dict[int, dict]:
    members: Dict[int, list] = {}
    for v, c in partition.items():
        if only is None or c == only:
            members.setdefault(c, []).append(v)
    out = {}
    for c, mem in members.items():
        mset = set(mem)
        internal = sum(1 for u in mem for w in G.successors(u) if w in mset)
        outgoing = sum(1 for u in mem for w in G.successors(u) if w not in mset)
        incoming = sum(1 for u in mem for w in G.predecessors(u) if w not in mset)

        def comp(attr):
            cnt = Counter(G.nodes[v].get(attr) for v in mem)
            return [{"value": k, "count": n, "share": round(n / len(mem), 4)} for k, n in cnt.most_common(top)]

        out[c] = {
            "community_id": c,
            "size": len(mem),
            "active_members": sum(1 for v in mem if G.nodes[v].get("account_active", False)),
            "internal_edges": internal,
            "edges_out_of_community": outgoing,
            "edges_into_community": incoming,
            "top_industries": comp("industry"),
            "top_niches": comp("niche"),
            "top_platforms": comp("platform"),
        }
    return out


def size_distribution(partition: Dict[str, int]) -> dict:
    sizes = sorted(Counter(partition.values()).values(), reverse=True)
    buckets = Counter()
    for s in sizes:
        b = "1" if s == 1 else "2-4" if s < 5 else "5-19" if s < 20 else "20-49" if s < 50 else "50-99" if s < 100 else "100+"
        buckets[b] += 1
    order = ["1", "2-4", "5-19", "20-49", "50-99", "100+"]
    return {"communities": len(sizes), "largest": sizes[0] if sizes else 0, "smallest": sizes[-1] if sizes else 0,
            "sizes_desc": sizes[:50], "histogram": {k: buckets[k] for k in order if buckets[k]}}
