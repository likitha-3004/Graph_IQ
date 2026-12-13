"""
Unified Independent Cascade (IC) propagation engine: the single source of
truth for expected influence spread in GraphIQ.

Definition
----------
sigma(S) = expected number of distinct nodes active when the cascade started
by seed set S stops. Seeds are included and every node is counted at most
once. Influence moves only along edge direction (u -> v: u can activate v),
each directed edge is tried at most once, with probability p_eff(u, v).

Estimation
----------
IC is equivalent in distribution to the live-edge model (Kempe, Kleinberg
and Tardos, 2003): flip every edge's coin once, keep it "live" with
probability p_eff, and the active set is everything reachable from S over
live edges. A "world" is one such sample.

* ``reference_simulate`` runs the literal frontier algorithm (one trial).
  It is the specification; tests check the fast path against it.
* ``LiveEdgeWorlds(R, seed)`` samples R worlds once from an explicit seed.
  Every seed set evaluated on the same worlds sees the same random
  scenarios (common random numbers). On fixed worlds the estimate
  sigma_hat(S) = mean_w |Reach_w(S)| is itself monotone and submodular, so
  marginal gains Delta(v|S) = sigma_hat(S+v) - sigma_hat(S) can never be
  negative, and comparisons between candidates have low variance.
* ``expected_spread`` propagates all R worlds at once with a sparse
  block-diagonal adjacency matrix (NumPy/SciPy frontier), and returns the
  mean, standard deviation and a 95% confidence interval of the mean.
* ``exact_expected_spread`` enumerates every live-edge outcome for graphs
  with at most 20 edges; tests use it to check the exact properties.
"""
from __future__ import annotations

import hashlib
import itertools
import math
import random
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

import networkx as nx
import numpy as np

from .probability import ENGINE_VERSION, ProbabilityModel, p_eff

Z_95 = 1.959963984540054


class UnknownSeedError(ValueError):
    def __init__(self, unknown: List[str]):
        self.unknown = unknown
        super().__init__(f"unknown seed ids: {unknown[:10]}")


# ── compiled graph ───────────────────────────────────────────────────────────
class CompiledGraph:
    """Integer-indexed CSR adjacency with p_eff computed once per edge."""

    def __init__(self, G: nx.DiGraph, model: ProbabilityModel):
        self.ids: List[str] = [str(n) for n in G.nodes()]
        self.index: Dict[str, int] = {n: i for i, n in enumerate(self.ids)}
        self.n = len(self.ids)
        src, dst, prob = [], [], []
        for u, v, d in G.edges(data=True):
            src.append(self.index[str(u)])
            dst.append(self.index[str(v)])
            prob.append(p_eff(d, model, u, v))
        src = np.asarray(src, dtype=np.int64)
        dst = np.asarray(dst, dtype=np.int64)
        prob = np.asarray(prob, dtype=np.float64)
        order = np.lexsort((dst, src))
        self.src, self.dst, self.prob = src[order], dst[order], prob[order]
        self.m = len(self.src)
        self.indptr = np.zeros(self.n + 1, dtype=np.int64)
        np.add.at(self.indptr, self.src + 1, 1)
        self.indptr = np.cumsum(self.indptr)
        # Python-list views for the pure-Python reference simulation
        self._ip = self.indptr.tolist()
        self._dst = self.dst.tolist()
        self._prob = self.prob.tolist()

    def to_index(self, seeds: Iterable[str]) -> List[int]:
        out, unknown, seen = [], [], set()
        for s in seeds:
            s = str(s)
            if s in seen:
                continue
            seen.add(s)
            i = self.index.get(s)
            if i is None:
                unknown.append(s)
            else:
                out.append(i)
        if unknown:
            raise UnknownSeedError(unknown)
        return out


# ── live-edge worlds (common random numbers) ─────────────────────────────────
class LiveEdgeWorlds:
    """R independent live-edge samples of the graph, drawn from one seed."""

    def __init__(self, cg: CompiledGraph, simulations: int, random_seed: int):
        if simulations < 1:
            raise ValueError("simulations must be >= 1")
        self.cg = cg
        self.R = int(simulations)
        self.random_seed = int(random_seed)
        rng = np.random.default_rng(self.random_seed)
        n, R = cg.n, self.R
        rows, cols = [], []
        for w in range(R):  # one world at a time keeps memory at O(E)
            live = rng.random(cg.m) < cg.prob
            rows.append(cg.src[live] + w * n)
            cols.append(cg.dst[live] + w * n)
        self.block_src = np.concatenate(rows) if rows else np.zeros(0, np.int64)
        self.block_dst = np.concatenate(cols) if cols else np.zeros(0, np.int64)
        self.live_edges = len(self.block_src)
        self._adj: Optional[List[Dict[int, List[int]]]] = None

    # frontier propagation of all worlds at once
    def reach_counts(self, seed_idx: Sequence[int]) -> np.ndarray:
        """|Reach_w(S)| for every world w (seeds included).

        Breadth-first search over the block graph of all R worlds, expanding only
        the current frontier through the source-indexed CSR arrays. The cost is
        proportional to the live edges the cascades actually touch, not to every
        live edge in every world (Phase 10: identical results, ~5-10x faster than
        one sparse matrix-vector product per level).
        """
        n, R = self.cg.n, self.R
        if len(seed_idx) == 0:
            return np.zeros(R, dtype=np.int64)
        indptr, indices = self._out_csr()
        active = np.zeros(R * n, dtype=bool)
        frontier = (np.arange(R)[:, None] * n + np.asarray(seed_idx)[None, :]).ravel()
        active[frontier] = True
        while frontier.size:
            starts, ends = indptr[frontier], indptr[frontier + 1]
            lens = ends - starts
            total = int(lens.sum())
            if total == 0:
                break
            offsets = np.repeat(starts - np.concatenate(([0], np.cumsum(lens)[:-1])), lens) + np.arange(total)
            nxt = indices[offsets]
            nxt = np.unique(nxt[~active[nxt]])
            active[nxt] = True
            frontier = nxt
        return active.reshape(R, n).sum(axis=1)

    def _out_csr(self):
        if getattr(self, "_csr", None) is None:
            order = np.argsort(self.block_src, kind="stable")
            counts = np.bincount(self.block_src, minlength=self.R * self.cg.n)
            indptr = np.concatenate(([0], np.cumsum(counts))).astype(np.int64)
            self._csr = (indptr, self.block_dst[order].astype(np.int64))
        return self._csr

    # per-world adjacency for incremental coverage (built lazily)
    def adjacency(self) -> List[Dict[int, List[int]]]:
        if self._adj is None:
            self._adj = self._build_adj(self.block_src, self.block_dst)
        return self._adj

    def reverse_adjacency(self) -> List[Dict[int, List[int]]]:
        if getattr(self, "_radj", None) is None:
            self._radj = self._build_adj(self.block_dst, self.block_src)
        return self._radj

    def _build_adj(self, frm: np.ndarray, to: np.ndarray) -> List[Dict[int, List[int]]]:
        n = self.cg.n
        adj: List[Dict[int, List[int]]] = [dict() for _ in range(self.R)]
        for b_s, b_d in zip(frm.tolist(), to.tolist()):
            w, s = divmod(b_s, n)
            adj[w].setdefault(s, []).append(b_d - w * n)
        return adj

    def has_out(self) -> np.ndarray:
        """(R, n) bool: node has at least one live out-edge in world w."""
        if getattr(self, "_has_out", None) is None:
            h = np.zeros(self.R * self.cg.n, dtype=bool)
            h[self.block_src] = True
            self._has_out = h.reshape(self.R, self.cg.n)
        return self._has_out


class CoverageState:
    """
    Incremental sigma_hat over fixed worlds. ``covered`` marks, per world, the
    nodes already reached by the seeds added so far (a set closed under live
    reachability). gain(v) counts nodes reachable from v that are not covered,
    which equals sigma_hat(S + v) - sigma_hat(S) exactly, and is >= 0.

    ``evaluations`` counts single-candidate gain evaluations (the unit CELF
    and CELF++ try to save); batched evaluations add one per candidate.
    """

    def __init__(self, worlds: LiveEdgeWorlds):
        self.worlds = worlds
        self.R, self.n = worlds.R, worlds.cg.n
        self.adj = worlds.adjacency()
        self.covered = bytearray(self.R * self.n)
        self._cov_np = np.frombuffer(self.covered, dtype=np.uint8).reshape(self.R, self.n)
        self.seeds: List[int] = []
        self.total = 0  # sum over worlds of |Reach_w(S)|
        self.evaluations = 0
        self.last_new: List[tuple] = []  # (world, node) pairs covered by the last add()

    def copy(self) -> "CoverageState":
        c = CoverageState.__new__(CoverageState)
        c.worlds, c.R, c.n, c.adj = self.worlds, self.R, self.n, self.adj
        c.covered = bytearray(self.covered)
        c._cov_np = np.frombuffer(c.covered, dtype=np.uint8).reshape(self.R, self.n)
        c.seeds, c.total, c.evaluations, c.last_new = list(self.seeds), self.total, 0, []
        return c

    def _bfs(self, w: int, v: int, extra: Optional[set] = None) -> set:
        base, cov, nbrs = w * self.n, self.covered, self.adj[w]
        seen = {v}
        stack = [v]
        while stack:
            x = stack.pop()
            for y in nbrs.get(x, ()):
                if y not in seen and not cov[base + y] and (extra is None or y not in extra):
                    seen.add(y)
                    stack.append(y)
        return seen

    def _walk(self, v: int, mark: bool) -> int:
        n, cov, total = self.n, self.covered, 0
        new = [] if mark else None
        for w in range(self.R):
            base = w * n
            if cov[base + v]:
                continue
            if v not in self.adj[w]:  # no live out-edges in this world
                total += 1
                if mark:
                    cov[base + v] = 1
                    new.append((w, v))
                continue
            seen = self._bfs(w, v)
            total += len(seen)
            if mark:
                for y in seen:
                    cov[base + y] = 1
                    new.append((w, y))
        if mark:
            self.last_new = new
        return total

    def gain(self, v: int) -> float:
        self.evaluations += 1
        return self._walk(v, mark=False) / self.R

    def gains(self, candidates: Sequence[int]) -> np.ndarray:
        """Batched exact gains for many candidates (same values as gain())."""
        cand = np.asarray(candidates, dtype=np.int64)
        if cand.size == 0:
            return np.zeros(0)
        self.evaluations += int(cand.size)
        cov = self._cov_np[:, cand].astype(bool)
        has_out = self.worlds.has_out()[:, cand]
        counts = (~cov & ~has_out).sum(axis=0).astype(np.int64)  # leaves: count 1 each
        ws, cs = np.nonzero(~cov & has_out)
        for w, c in zip(ws.tolist(), cs.tolist()):
            counts[c] += len(self._bfs(w, int(cand[c])))
        return counts / self.R

    def gain_given(self, v: int, u: Optional[int]) -> float:
        """sigma_hat(S + u + v) - sigma_hat(S + u) without committing u (CELF++).

        Reach_w(u) given the committed seeds is cached until u or the seed set
        changes (Phase 10): CELF++ asks for many v against the same previous
        best u, and recomputing u's reach in every world dominated its runtime.
        """
        if u is None or u == v:
            return self.gain(v) if u is None else 0.0
        self.evaluations += 1
        key = (u, len(self.seeds), self.total)
        if getattr(self, "_given_key", None) != key:
            cov, n = self.covered, self.n
            self._given_reach = [set() if cov[w * n + u] else self._bfs(w, u) for w in range(self.R)]
            self._given_key = key
        n, cov, total = self.n, self.covered, 0
        for w in range(self.R):
            if cov[w * n + v]:
                continue
            extra = self._given_reach[w]
            if v in extra:
                continue
            total += len(self._bfs(w, v, extra))
        return total / self.R

    def affected_by_last_add(self) -> set:
        """
        Nodes whose gain changed in the last add(): the newly covered nodes and
        every still-uncovered node that can reach one of them over live edges.
        All other nodes keep exactly the same gain (BLII local update).
        """
        radj = self.worlds.reverse_adjacency()
        affected = set()
        by_world: Dict[int, List[int]] = {}
        for w, x in self.last_new:
            by_world.setdefault(w, []).append(x)
        n, cov = self.n, self.covered
        for w, xs in by_world.items():
            base, r = w * n, radj[w]
            seen = set(xs)
            stack = list(xs)
            while stack:
                x = stack.pop()
                for y in r.get(x, ()):
                    if y not in seen and not cov[base + y]:
                        seen.add(y)
                        stack.append(y)
            affected |= seen
        return affected

    def add(self, v: int) -> float:
        g = self._walk(v, mark=True)
        self.seeds.append(v)
        self.total += g
        return g / self.R

    @property
    def spread(self) -> float:
        return self.total / self.R


# ── result ───────────────────────────────────────────────────────────────────
@dataclass
class SpreadResult:
    seed_ids: List[str]
    expected_spread: float
    standard_deviation: float
    standard_error: float
    confidence_interval: List[float]
    trial_percentile_interval: List[float]
    min_spread: int
    max_spread: int
    simulation_count: int
    random_seed: int
    eligible_node_count: int
    dataset_hash: str
    probability_model: dict
    method: str
    cascade_distribution: List[int] = field(default_factory=list)
    cached: bool = False

    @property
    def activated_node_count(self) -> int:
        return int(round(self.expected_spread))

    @property
    def spread_percentage(self) -> float:
        return 100.0 * self.expected_spread / self.eligible_node_count if self.eligible_node_count else 0.0

    def to_dict(self) -> dict:
        return {
            "seed_ids": self.seed_ids,
            "activated_node_count": self.activated_node_count,
            "expected_spread": round(self.expected_spread, 4),
            "spread_percentage": round(self.spread_percentage, 4),
            "eligible_node_count": self.eligible_node_count,
            "standard_deviation": round(self.standard_deviation, 4),
            "standard_error": round(self.standard_error, 4),
            "confidence_interval": [round(x, 4) for x in self.confidence_interval],
            "confidence_level": 0.95,
            "trial_percentile_interval": self.trial_percentile_interval,
            "min_spread": self.min_spread,
            "max_spread": self.max_spread,
            "simulation_count": self.simulation_count,
            "random_seed": self.random_seed,
            "dataset_hash": self.dataset_hash,
            "probability_model": self.probability_model,
            "method": self.method,
            "reproducibility": {
                "rng": "numpy.random.default_rng (PCG64)",
                "random_seed": self.random_seed,
                "simulation_count": self.simulation_count,
                "engine_version": ENGINE_VERSION,
                "dataset_hash": self.dataset_hash,
                "model_hash": self.probability_model.get("model_hash"),
            },
            "cascade_distribution": self.cascade_distribution,
            "cached": self.cached,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SpreadResult":
        return cls(
            seed_ids=d["seed_ids"], expected_spread=d["expected_spread"],
            standard_deviation=d["standard_deviation"], standard_error=d["standard_error"],
            confidence_interval=d["confidence_interval"],
            trial_percentile_interval=d["trial_percentile_interval"],
            min_spread=d["min_spread"], max_spread=d["max_spread"],
            simulation_count=d["simulation_count"], random_seed=d["random_seed"],
            eligible_node_count=d["eligible_node_count"], dataset_hash=d["dataset_hash"],
            probability_model=d["probability_model"], method=d["method"],
            cascade_distribution=d.get("cascade_distribution", []), cached=True,
        )


def summarise(sizes: np.ndarray, k: int, n: int) -> dict:
    sizes = np.asarray(sizes, dtype=float)
    R = len(sizes)
    mean = float(sizes.mean()) if R else 0.0
    sd = float(sizes.std(ddof=1)) if R > 1 else 0.0
    se = sd / math.sqrt(R) if R else 0.0
    lo = max(float(k), mean - Z_95 * se)
    hi = min(float(n), mean + Z_95 * se)
    q = np.quantile(sizes, [0.025, 0.975]) if R else [0, 0]
    return {"mean": mean, "sd": sd, "se": se, "ci": [lo, hi],
            "pct": [float(q[0]), float(q[1])], "min": int(sizes.min()) if R else 0,
            "max": int(sizes.max()) if R else 0}


# ── engine ───────────────────────────────────────────────────────────────────
class SpreadEngine:
    def __init__(self, G: nx.DiGraph, model: Optional[ProbabilityModel] = None,
                 dataset_hash: str = "unversioned", cache=None, max_cached_worlds: int = 4):
        self.model = model or ProbabilityModel()
        self.cg = CompiledGraph(G, self.model)
        self.dataset_hash = dataset_hash
        self.cache = cache
        self._worlds: "OrderedDict[tuple, LiveEdgeWorlds]" = OrderedDict()
        self._max_worlds = max_cached_worlds

    # ── basics ────────────────────────────────────────────────────────────
    @property
    def eligible_node_count(self) -> int:
        """Denominator for spread_percentage: every node in the graph
        (active, inactive and isolated creators alike), seeds included."""
        return self.cg.n

    def probability_model_info(self) -> dict:
        return {**self.model.to_dict(), "model_hash": self.model.model_hash}

    def p_eff(self, u: str, v: str) -> float:
        i, j = self.cg.index[str(u)], self.cg.index[str(v)]
        lo, hi = self.cg.indptr[i], self.cg.indptr[i + 1]
        pos = lo + np.searchsorted(self.cg.dst[lo:hi], j)
        if pos < hi and self.cg.dst[pos] == j:
            return float(self.cg.prob[pos])
        raise KeyError(f"no edge {u}->{v}")

    def worlds(self, simulations: int, random_seed: int) -> LiveEdgeWorlds:
        key = (int(simulations), int(random_seed))
        w = self._worlds.get(key)
        if w is None:
            w = LiveEdgeWorlds(self.cg, simulations, random_seed)
            self._worlds[key] = w
            while len(self._worlds) > self._max_worlds:
                self._worlds.popitem(last=False)
        else:
            self._worlds.move_to_end(key)
        return w

    def coverage(self, simulations: int, random_seed: int) -> CoverageState:
        return CoverageState(self.worlds(simulations, random_seed))

    # ── reference IC (literal frontier algorithm) ────────────────────────
    def reference_simulate(self, seeds: Iterable[str], rng: random.Random) -> set:
        """One IC trial; returns the set of activated node ids (seeds included)."""
        ip, dst, prob, ids = self.cg._ip, self.cg._dst, self.cg._prob, self.cg.ids
        seed_idx = self.cg.to_index(seeds)
        active = set(seed_idx)
        frontier = list(seed_idx)
        while frontier:
            nxt = []
            for u in frontier:  # each node is in a frontier once -> each edge tried once
                for e in range(ip[u], ip[u + 1]):
                    v = dst[e]
                    if v not in active and rng.random() < prob[e]:
                        active.add(v)
                        nxt.append(v)
            frontier = nxt
        return {ids[i] for i in active}

    def reference_estimate(self, seeds: Sequence[str], simulations: int, random_seed: int) -> SpreadResult:
        rng = random.Random(random_seed)
        seeds = list(dict.fromkeys(str(s) for s in seeds))
        sizes = np.array([len(self.reference_simulate(seeds, rng)) for _ in range(simulations)])
        return self._result(seeds, sizes, simulations, random_seed, "reference_frontier")

    # ── Monte Carlo expected spread (vectorised, CRN) ────────────────────
    def cache_key(self, seed_ids: Sequence[str], simulations: int, random_seed: int, method: str) -> str:
        digest = hashlib.sha256(",".join(sorted(seed_ids)).encode()).hexdigest()[:32]
        return (f"graphiq:spread:{ENGINE_VERSION}:{self.dataset_hash}:{self.model.model_hash}:"
                f"{method}:{simulations}:{random_seed}:{digest}")

    def expected_spread(self, seeds: Sequence[str], simulations: int = 1000,
                        random_seed: int = 2026, use_cache: bool = True) -> SpreadResult:
        seed_ids = list(dict.fromkeys(str(s) for s in seeds))
        idx = self.cg.to_index(seed_ids)
        method = "live_edge_monte_carlo"
        key = self.cache_key(seed_ids, simulations, random_seed, method)
        if self.cache is not None:
            if use_cache:
                hit = self.cache.get(key)
                if hit is not None:
                    return SpreadResult.from_dict(hit)
            else:
                # Fresh computation requested: skip the read. The result is a
                # deterministic function of the key, so it still refreshes the entry.
                self.cache.bypassed += 1
        sizes = self.worlds(simulations, random_seed).reach_counts(idx)
        res = self._result(seed_ids, sizes, simulations, random_seed, method)
        if self.cache is not None:
            self.cache.set(key, res.to_dict())
        return res

    def marginal_gain(self, v: str, S: Sequence[str], simulations: int = 1000,
                      random_seed: int = 2026) -> float:
        """Delta(v|S) = sigma_hat(S + v) - sigma_hat(S) on common worlds (>= 0)."""
        state = self.coverage(simulations, random_seed)
        for i in self.cg.to_index(S):
            state.add(i)
        (vi,) = self.cg.to_index([v])
        return state.gain(vi)

    def _result(self, seed_ids, sizes, simulations, random_seed, method) -> SpreadResult:
        s = summarise(sizes, len(seed_ids), self.cg.n)
        return SpreadResult(
            seed_ids=list(seed_ids), expected_spread=s["mean"], standard_deviation=s["sd"],
            standard_error=s["se"], confidence_interval=s["ci"],
            trial_percentile_interval=s["pct"], min_spread=s["min"], max_spread=s["max"],
            simulation_count=int(simulations), random_seed=int(random_seed),
            eligible_node_count=self.cg.n, dataset_hash=self.dataset_hash,
            probability_model=self.probability_model_info(), method=method,
            cascade_distribution=[int(x) for x in np.asarray(sizes)[:50]],
        )

    # ── exact value for tiny graphs (tests) ──────────────────────────────
    def exact_expected_spread(self, seeds: Sequence[str], max_edges: int = 20) -> float:
        cg = self.cg
        if cg.m > max_edges:
            raise ValueError(f"exact enumeration limited to {max_edges} edges (graph has {cg.m})")
        seed_idx = cg.to_index(seeds)
        if not seed_idx:
            return 0.0
        total = 0.0
        for mask in itertools.product((False, True), repeat=cg.m):
            pr = 1.0
            adj: Dict[int, List[int]] = {}
            for e, live in enumerate(mask):
                p = cg._prob[e]
                pr *= p if live else (1.0 - p)
                if live:
                    adj.setdefault(int(cg.src[e]), []).append(cg._dst[e])
            if pr == 0.0:
                continue
            seen = set(seed_idx)
            stack = list(seed_idx)
            while stack:
                x = stack.pop()
                for y in adj.get(x, ()):
                    if y not in seen:
                        seen.add(y)
                        stack.append(y)
            total += pr * len(seen)
        return total

    def info(self) -> dict:
        return {
            "engine_version": ENGINE_VERSION,
            "nodes": self.cg.n,
            "edges": self.cg.m,
            "eligible_node_count": self.eligible_node_count,
            "dataset_hash": self.dataset_hash,
            "probability_model": self.probability_model_info(),
            "edge_probability_mean": round(float(self.cg.prob.mean()), 6) if self.cg.m else 0.0,
        }


def model_from_env(env: Optional[dict] = None) -> ProbabilityModel:
    import os

    env = env if env is not None else os.environ
    return ProbabilityModel(
        overlap_adjustment=env.get("SPREAD_OVERLAP_ADJUSTMENT", "none"),
        overlap_strength=float(env.get("SPREAD_OVERLAP_STRENGTH", "0") or 0),
        missing_policy=env.get("SPREAD_MISSING_EDGE_POLICY", "error"),
    )


__all__ = [
    "CompiledGraph", "LiveEdgeWorlds", "CoverageState", "SpreadEngine", "SpreadResult",
    "UnknownSeedError", "model_from_env",
]
