"""
AnalyticsStore: computes every graph metric once per (dataset, config) and
serves node objects, rankings, community summaries and topology views. All
API endpoints read from one store, so no analytics logic is duplicated.
"""
from __future__ import annotations

import heapq
import math
import time
from datetime import datetime, timezone
from typing import Dict, List, Mapping, Optional, Tuple

import networkx as nx

from . import centrality as C
from .communities import community_summaries, detect_communities, size_distribution
from .config import SCORABLE_METRICS, AnalyticsConfig, validate_weights

RANK_KEYS = {
    "influence_score": "influence_score",
    "pagerank": "pagerank",
    "betweenness": "betweenness",
    "betweenness_unweighted": "betweenness_unweighted",
    "closeness": "closeness",
    "closeness_weighted": "closeness_weighted",
    "degree": "total_degree",
    "degree_centrality": "degree_centrality",
    "total_degree": "total_degree",
    "out_degree": "out_degree",
    "in_degree": "in_degree",
    "weighted_degree": "out_strength",
    "out_strength": "out_strength",
    "in_strength": "in_strength",
    "expected_spread": "expected_spread",
}

EDGE_FIELDS = ("interaction_frequency", "interaction_count", "collaboration_count", "response_rate",
               "relationship_duration", "relationship_type", "last_interaction", "audience_overlap")


def _txt(v) -> str:
    return str(v or "").strip().lower()


class AnalyticsStore:
    def __init__(self, G: nx.DiGraph, edge_prob: Mapping[Tuple[str, str], float],
                 config: Optional[AnalyticsConfig] = None, dataset_version: str = "unversioned",
                 singleton_spread: Optional[Mapping[str, float]] = None, spread_meta: Optional[dict] = None,
                 precomputed: Optional[dict] = None):
        """precomputed: the dict from export_metrics() of a store built on the same dataset
        and config (graphiq_analytics.metrics_cache). The expensive metrics are then loaded,
        not recomputed; everything derived from them is rebuilt identically."""
        self.G = G
        self.cfg = config or AnalyticsConfig()
        self.dataset_version = dataset_version
        self.timings: Dict[str, float] = {}
        t_all = time.perf_counter()

        def timed(name, fn):
            t = time.perf_counter()
            out = fn()
            self.timings[name] = round(time.perf_counter() - t, 4)
            return out

        self.H = timed("weighted_graph", lambda: C.weighted_graph(G, edge_prob, self.cfg.distance_epsilon))
        if precomputed is not None:
            m = precomputed
            deg, pr = m["degree"], m["pagerank"]
            btw_w, btw_u, clo, clo_w = m["betweenness"], m["betweenness_unweighted"], m["closeness"], m["closeness_weighted"]
            self.btw_meta_w, self.btw_meta_u = m["betweenness_meta_weighted"], m["betweenness_meta_unweighted"]
            self.partition: Dict[str, int] = {k: int(v) for k, v in m["partition"].items()}
            self.modularity: float = float(m["modularity"])
            self.loaded_from_cache = True
        else:
            deg = timed("degree", lambda: C.degree_metrics(self.H))
            pr = timed("pagerank", lambda: C.influence_pagerank(self.H, self.cfg))
            btw_w, self.btw_meta_w = timed("betweenness_weighted", lambda: C.betweenness(self.H, self.cfg, True))
            btw_u, self.btw_meta_u = timed("betweenness_unweighted", lambda: C.betweenness(self.H, self.cfg, False))
            clo = timed("closeness", lambda: C.out_closeness(self.H, weighted=False))
            clo_w = timed("closeness_weighted", lambda: C.out_closeness(self.H, weighted=True))
            comm = timed("louvain", lambda: detect_communities(self.H, self.cfg.louvain_seed,
                                                               self.cfg.louvain_resolution, self.cfg.louvain_weighted))
            self.partition: Dict[str, int] = comm["partition"]
            self.modularity: float = comm["modularity"]
            self.loaded_from_cache = False
        self._export = {"degree": deg, "pagerank": pr, "betweenness": btw_w, "betweenness_unweighted": btw_u,
                        "closeness": clo, "closeness_weighted": clo_w, "partition": self.partition,
                        "modularity": self.modularity, "betweenness_meta_weighted": self.btw_meta_w,
                        "betweenness_meta_unweighted": self.btw_meta_u}
        self.spread_meta = spread_meta or {}
        self.has_spread = singleton_spread is not None

        self.nodes: List[str] = list(G.nodes())
        self.raw: Dict[str, dict] = {}
        for v in self.nodes:
            r = dict(deg[v])
            r.update(pagerank=pr.get(v, 0.0), betweenness=btw_w.get(v, 0.0),
                     betweenness_unweighted=btw_u.get(v, 0.0), closeness=clo.get(v, 0.0),
                     closeness_weighted=clo_w.get(v, 0.0))
            if self.has_spread:
                r["expected_spread"] = float(singleton_spread.get(v, 0.0))
            self.raw[v] = r
        # min-max normalisation over ALL nodes (stable whatever filter a request uses)
        self.norm: Dict[str, Dict[str, float]] = {v: {} for v in self.nodes}
        for m in SCORABLE_METRICS:
            nm = C.minmax({v: self.raw[v][m] for v in self.nodes})
            for v in self.nodes:
                self.norm[v][m] = nm.get(v, 0.0)
        self._score_cache: Dict[tuple, Dict[str, dict]] = {}
        self._rank_cache: Dict[tuple, Dict[str, int]] = {}
        self.default_scores = self.scores(self.cfg.score_weights)
        self.community_info = community_summaries(G, self.partition)
        self.timings["total"] = round(time.perf_counter() - t_all, 4)
        self.computed_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    def export_metrics(self) -> dict:
        """The expensive per-node metrics, JSON-serialisable, for the metrics cache."""
        return self._export

    # ── scoring ────────────────────────────────────────────────────────────
    def scores(self, weights: Optional[Dict[str, float]] = None) -> Dict[str, dict]:
        w = validate_weights(weights or self.cfg.score_weights)
        key = tuple(sorted(w.items()))
        if key not in self._score_cache:
            out = {}
            for v in self.nodes:
                contrib = {m: w[m] * self.norm[v][m] for m in w}
                out[v] = {"score": sum(contrib.values()), "contributions": contrib}
            self._score_cache[key] = out
        return self._score_cache[key]

    def metric_values(self, metric: str, weights: Optional[Dict[str, float]] = None) -> Dict[str, float]:
        col = RANK_KEYS.get(metric)
        if col is None:
            raise ValueError(f"unknown ranking metric '{metric}'; choose from {sorted(RANK_KEYS)}")
        if col == "influence_score":
            sc = self.scores(weights)
            return {v: sc[v]["score"] for v in self.nodes}
        if col == "expected_spread" and not self.has_spread:
            raise ValueError("expected_spread was not evaluated for this store")
        return {v: self.raw[v][col] for v in self.nodes}

    def global_ranks(self, metric: str, weights: Optional[Dict[str, float]] = None) -> Dict[str, int]:
        key = (metric, tuple(sorted((weights or {}).items())))
        if key not in self._rank_cache:
            vals = self.metric_values(metric, weights)
            self._rank_cache[key] = C.standard_competition_rank(vals, self.nodes, descending=True)
        return self._rank_cache[key]

    # ── node objects ───────────────────────────────────────────────────────
    def _attrs(self, v: str) -> dict:
        a = self.G.nodes[v]
        return {"name": a.get("influencer_name"), "industry": a.get("industry"), "niche": a.get("niche"),
                "platform": a.get("platform"), "followers": a.get("followers"),
                "engagement_rate": a.get("engagement_rate"), "cost_quote": a.get("cost_quote"),
                "account_active": a.get("account_active")}

    def node_object(self, v: str, weights: Optional[Dict[str, float]] = None, full: bool = True) -> dict:
        if v not in self.raw:
            raise KeyError(v)
        r, n = self.raw[v], self.norm[v]
        sc = self.scores(weights)[v]
        w = validate_weights(weights or self.cfg.score_weights)
        obj = {
            "influencer_id": v,
            **self._attrs(v),
            "community_id": self.partition.get(v, -1),
            "degree_metrics": {k: r[k] for k in ("in_degree", "out_degree", "total_degree", "degree_centrality")},
            "weighted_strength": {"in_strength": round(r["in_strength"], 6), "out_strength": round(r["out_strength"], 6),
                                  "total_strength": round(r["in_strength"] + r["out_strength"], 6)},
            "pagerank": r["pagerank"],
            "betweenness": r["betweenness"],
            "betweenness_unweighted": r["betweenness_unweighted"],
            "closeness": r["closeness"],
            "closeness_weighted": r["closeness_weighted"],
            "influence_score": {
                "score": round(sc["score"], 6),
                "weights": w,
                "contributions": {k: round(x, 6) for k, x in sc["contributions"].items()},
                "normalized_inputs": {k: round(n[k], 6) for k in w},
                "raw_inputs": {k: r[k] for k in w},
                "type": "heuristic centrality score (not propagation spread)",
            },
            "rank": {"influence_score": self.global_ranks("influence_score", weights)[v]},
        }
        if self.has_spread:
            obj["expected_spread_singleton"] = {"value": round(r["expected_spread"], 4),
                                                "simulation_count": int(self.spread_meta.get("simulation_count", 0)),
                                                "random_seed": int(self.spread_meta.get("random_seed", 0)),
                                                "type": "sigma({v}) from the unified IC engine"}
            obj["rank"]["expected_spread"] = self.global_ranks("expected_spread")[v]
        if full:
            for m in ("pagerank", "betweenness", "closeness", "out_degree", "out_strength"):
                obj["rank"][m] = self.global_ranks(m)[v]
            obj["normalized"] = {k: round(n[k], 6) for k in SCORABLE_METRICS}
        return obj

    def node_summary(self, v: str, weights: Optional[Dict[str, float]] = None) -> dict:
        """Compact node record for lists and topology (one canonical name per field)."""
        r = self.raw[v]
        a = self.G.nodes[v]
        d = {
            "influencer_id": v, "name": a.get("influencer_name"),
            "industry": a.get("industry"), "niche": a.get("niche"), "platform": a.get("platform"),
            "followers": a.get("followers"), "engagement_rate": a.get("engagement_rate"),
            "cost_quote": a.get("cost_quote"), "account_active": a.get("account_active"),
            "community_id": self.partition.get(v, -1),
            "in_degree": r["in_degree"], "out_degree": r["out_degree"],
            "degree_centrality": round(r["degree_centrality"], 6),
            "out_strength": round(r["out_strength"], 6), "pagerank": round(r["pagerank"], 8),
            "betweenness": round(r["betweenness"], 8), "closeness": round(r["closeness"], 6),
            "influence_score": round(self.scores(weights)[v]["score"], 6),
        }
        if self.has_spread:
            d["expected_spread_singleton"] = round(r["expected_spread"], 4)
        return d

    # ── rankings ───────────────────────────────────────────────────────────
    def filter_nodes(self, active_only: bool = True, industry: Optional[str] = None,
                     niche: Optional[str] = None, community_id: Optional[int] = None) -> List[str]:
        ind, nic = _txt(industry), _txt(niche)
        out = []
        for v in self.nodes:
            a = self.G.nodes[v]
            if active_only and not a.get("account_active", False):
                continue
            if ind and ind not in ("all",) and ind not in _txt(a.get("industry")):
                continue
            if nic and nic not in ("all",) and nic not in _txt(a.get("niche")):
                continue
            if community_id is not None and self.partition.get(v) != community_id:
                continue
            out.append(v)
        return out

    def ranking(self, rank_by: str = "influence_score", order: str = "desc", page: int = 1, page_size: int = 50,
                active_only: bool = True, industry: Optional[str] = None, niche: Optional[str] = None,
                community_id: Optional[int] = None, weights: Optional[Dict[str, float]] = None,
                search: Optional[str] = None, min_cost: Optional[float] = None, max_cost: Optional[float] = None,
                min_influence_score: Optional[float] = None) -> dict:
        """search: case-insensitive substring of the creator id or name; min_cost / max_cost: the stored
        cost_quote (INR); min_influence_score: the stored influence score. All are applied before paging;
        positions are within the filtered set and global_rank is unaffected."""
        if min_cost is not None and max_cost is not None and min_cost > max_cost:
            raise ValueError("min_cost must not exceed max_cost")
        if order not in ("asc", "desc"):
            raise ValueError("order must be 'asc' or 'desc'")
        vals = self.metric_values(rank_by, weights)
        ranks = self.global_ranks(rank_by, weights)
        pool = self.filter_nodes(active_only, industry, niche, community_id)
        q = (search or "").strip().lower()
        if q:
            pool = [v for v in pool if q in v.lower() or q in str(self.G.nodes[v].get("influencer_name", "")).lower()]
        if min_cost is not None or max_cost is not None:
            lo = -math.inf if min_cost is None else min_cost
            hi = math.inf if max_cost is None else max_cost
            pool = [v for v in pool if self.G.nodes[v].get("cost_quote") is not None
                    and lo <= float(self.G.nodes[v]["cost_quote"]) <= hi]
        if min_influence_score is not None:
            sc = self.scores(weights)
            pool = [v for v in pool if sc[v]["score"] >= min_influence_score]
        pool.sort(key=lambda v: ((-vals[v] if order == "desc" else vals[v]), v))
        total = len(pool)
        start = (page - 1) * page_size
        items = []
        for pos, v in enumerate(pool[start:start + page_size], start + 1):
            s = self.node_summary(v, weights)
            s.update(value=vals[v], position=pos, global_rank=ranks[v])
            items.append(s)
        return {"rank_by": rank_by, "order": order, "page": page, "page_size": page_size, "total": total,
                "pages": max(1, math.ceil(total / page_size)) if page_size else 1,
                "filters": {"active_only": active_only, "industry": industry, "niche": niche,
                            "community_id": community_id, "search": q or None,
                            "min_cost": min_cost, "max_cost": max_cost, "min_influence_score": min_influence_score},
                "score_weights": validate_weights(weights or self.cfg.score_weights) if rank_by == "influence_score" else None,
                "items": items}

    # ── edges and topology ─────────────────────────────────────────────────
    def has_edge(self, u: str, v: str) -> bool:
        return self.G.has_edge(u, v)

    def edge_record(self, u: str, v: str) -> dict:
        d = self.G.edges[u, v]
        p = self.H.edges[u, v]["p"] if self.H.has_edge(u, v) else 0.0
        rec = {"source": u, "target": v, "activation_probability": p,
               "influence_probability": d.get("influence_probability"),
               "reciprocal": self.G.has_edge(v, u)}
        for f in EDGE_FIELDS:
            if f in d:
                rec[f] = d[f]
        return rec

    def _subgraph(self, nodes: List[str], weights=None, extra_meta: Optional[dict] = None, center: Optional[str] = None) -> dict:
        nset = set(nodes)
        edges = [self.edge_record(u, v) for u in nodes for v in self.G.successors(u) if v in nset]
        node_recs = []
        for v in nodes:
            s = self.node_summary(v, weights)
            if center is not None:
                s["is_center"] = v == center
            node_recs.append(s)
        sub = self.G.subgraph(nodes)
        meta = {"node_count": len(nodes), "edge_count": len(edges),
                "weakly_connected_components": nx.number_weakly_connected_components(sub) if nodes else 0,
                "edge_semantics": "source -> target: target follows the source; influence flows source to target",
                "dataset_version": self.dataset_version}
        meta.update(extra_meta or {})
        return {"nodes": node_recs, "edges": edges, "meta": meta}

    def _best_first(self, seeds: List[str], max_nodes: int, direction: str = "both",
                    allowed: Optional[set] = None, max_hops: Optional[int] = None) -> List[str]:
        """
        Grow from the seed nodes along real edges, always adding the frontier
        node joined by the most probable edge (ties: lower id). Every added
        node is attached to the selection by a real edge.
        """
        chosen: List[str] = []
        hops: Dict[str, int] = {}
        heap: List[tuple] = []
        for s in seeds:
            if s not in hops:
                hops[s] = 0
                chosen.append(s)

        def push(x):
            if max_hops is not None and hops[x] >= max_hops:
                return
            nbrs = []
            if direction in ("both", "out"):
                nbrs += [(self.H.edges[x, y]["p"], y) for y in self.H.successors(x)]
            if direction in ("both", "in"):
                nbrs += [(self.H.edges[y, x]["p"], y) for y in self.H.predecessors(x)]
            for p, y in nbrs:
                if y not in hops and (allowed is None or y in allowed):
                    heapq.heappush(heap, (-p, hops[x] + 1, y))

        for s in list(chosen):
            push(s)
        while heap and len(chosen) < max_nodes:
            _, h, y = heapq.heappop(heap)
            if y in hops:
                continue
            hops[y] = h
            chosen.append(y)
            push(y)
        return chosen[:max_nodes]

    def sample(self, hubs: int = 5, max_nodes: int = 120, rank_by: str = "influence_score",
               active_only: bool = True, industry: Optional[str] = None, niche: Optional[str] = None,
               community_id: Optional[int] = None, weights=None) -> dict:
        """Network sample around the top hubs (by rank_by), grown best-first along real edges."""
        vals = self.metric_values(rank_by, weights)
        pool = self.filter_nodes(active_only, industry, niche, community_id)
        hub_list = sorted(pool, key=lambda v: (-vals[v], v))[:max(1, hubs)]
        allowed = set(self.filter_nodes(False, None, None, community_id)) if community_id is not None else None
        nodes = self._best_first(hub_list, max_nodes, "both", allowed)
        return self._subgraph(nodes, weights, {"method": "best-first expansion from hubs along most probable edges",
                                               "hubs": hub_list, "rank_by": rank_by})

    def ego(self, v: str, radius: int = 1, max_nodes: int = 60, direction: str = "both", weights=None) -> dict:
        if v not in self.raw:
            raise KeyError(v)
        if direction not in ("both", "out", "in"):
            raise ValueError("direction must be both, out or in")
        nodes = self._best_first([v], max_nodes, direction, None, max_hops=radius)
        out = self._subgraph(nodes, weights, {"method": f"ego graph, radius {radius}, direction {direction}",
                                              "center": v, "radius": radius}, center=v)
        out["center"] = self.node_object(v, weights)
        out["incoming"] = sorted((self.edge_record(u, v) for u in self.G.predecessors(v)),
                                 key=lambda e: (-e["activation_probability"], e["source"]))
        out["outgoing"] = sorted((self.edge_record(v, w) for w in self.G.successors(v)),
                                 key=lambda e: (-e["activation_probability"], e["target"]))
        return out

    def community_subgraph(self, cid: int, max_nodes: int = 150, weights=None) -> dict:
        members = [v for v in self.nodes if self.partition.get(v) == cid]
        if not members:
            raise KeyError(cid)
        sc = self.scores(weights)
        top = sorted(members, key=lambda v: (-sc[v]["score"], v))[:max_nodes]
        out = self._subgraph(top, weights, {"method": "community members by influence score",
                                            "community_id": cid, "community_size": len(members),
                                            "truncated": len(members) > len(top)})
        out["community"] = self.community_info[cid]
        return out

    def neighbors(self, v: str, direction: str = "both", page: int = 1, page_size: int = 50) -> dict:
        if v not in self.raw:
            raise KeyError(v)
        res = {"influencer_id": v}
        for name, edges in (("incoming", [self.edge_record(u, v) for u in self.G.predecessors(v)]),
                            ("outgoing", [self.edge_record(v, w) for w in self.G.successors(v)])):
            if (direction == "in" and name == "outgoing") or (direction == "out" and name == "incoming"):
                continue
            key = "source" if name == "incoming" else "target"
            edges.sort(key=lambda e: (-e["activation_probability"], e[key]))
            start = (page - 1) * page_size
            res[name] = {"total": len(edges), "items": [{**e, "neighbor": self.node_summary(e[key])}
                                                         for e in edges[start:start + page_size]]}
        res["page"], res["page_size"] = page, page_size
        return res

    # ── communities and metadata ───────────────────────────────────────────
    def communities(self, page: int = 1, page_size: int = 50) -> dict:
        items = sorted(self.community_info.values(), key=lambda c: (-c["size"], c["community_id"]))
        start = (page - 1) * page_size
        return {"modularity": round(self.modularity, 6), "count": len(items),
                "distribution": size_distribution(self.partition), "page": page, "page_size": page_size,
                "items": items[start:start + page_size], "metadata": self.metadata()["louvain"]}

    def metadata(self) -> dict:
        return {
            "dataset_version": self.dataset_version,
            "config": self.cfg.to_dict(),
            "config_hash": self.cfg.config_hash,
            "computed_at": self.computed_at,
            "nodes": len(self.nodes),
            "edges": self.H.number_of_edges(),
            "active_nodes": sum(1 for v in self.nodes if self.G.nodes[v].get("account_active", False)),
            "timings_s": self.timings,
            "pagerank": {"graph": "reversed (endorsement direction: follower -> followed)", "weight": "p",
                         "alpha": self.cfg.pagerank_alpha, "tol": self.cfg.pagerank_tol,
                         "max_iter": self.cfg.pagerank_max_iter, "dangling": "uniform redistribution",
                         "normalization": "sums to 1"},
            "betweenness": {"weighted": self.btw_meta_w, "unweighted": self.btw_meta_u},
            "closeness": {"direction": "out (distances from the creator)",
                          "normalization": "Wasserman-Faust: (r/s) * (r/(n-1)), 0 if nothing reachable",
                          "weighted_distance": "-ln p"},
            "louvain": {"seed": self.cfg.louvain_seed, "resolution": self.cfg.louvain_resolution,
                        "weighted": self.cfg.louvain_weighted, "weight": "p(u,v) + p(v,u)",
                        "modularity": round(self.modularity, 6), "communities": len(self.community_info),
                        "id_order": "0 = largest community"},
            "normalization": "min-max over all nodes for every score input",
            "influence_score": {"weights": self.cfg.score_weights,
                                "type": "heuristic centrality score (not propagation spread)"},
            "expected_spread": self.spread_meta if self.has_spread else None,
        }
