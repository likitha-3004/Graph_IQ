"""
Benchmark the unified IC engine on the committed dataset.

    python benchmarks/bench_spread.py            # prints a Markdown table + JSON

Measures, for 200 / 500 / 1,000 simulations and seed-set sizes 1-100:
  * world sampling (one-off per (simulations, seed), then reused),
  * vectorised expected_spread on cached worlds,
  * the pure-Python reference frontier algorithm,
  * CELF selection for a 50,000 budget.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)

from graphiq_data import load_validated_graph  # noqa: E402
from graphiq_engine import SpreadEngine  # noqa: E402


def timed(fn, repeat=3):
    best = float("inf")
    out = None
    for _ in range(repeat):
        t = time.perf_counter()
        out = fn()
        best = min(best, time.perf_counter() - t)
    return best, out


def main():
    bundle = load_validated_graph(BACKEND, strict=True)
    G = bundle.graph
    E = SpreadEngine(G, dataset_hash=bundle.fingerprint)
    by_out = sorted(G, key=lambda n: (-G.out_degree(n), n))
    rows, raw = [], {"dataset_version": bundle.dataset_version, "nodes": E.cg.n, "edges": E.cg.m, "runs": []}
    for R in (200, 500, 1000):
        t_world, _ = timed(lambda: SpreadEngine(G, dataset_hash="b").worlds(R, 1), repeat=1)
        E.worlds(R, 1)  # cache
        for k in (1, 5, 10, 25, 50, 100):
            seeds = by_out[:k]
            t_fast, res = timed(lambda: E.expected_spread(seeds, R, 1, use_cache=False))
            t_ref, ref = timed(lambda: E.reference_estimate(seeds, R, 2), repeat=1)
            row = {"simulations": R, "seeds": k, "world_sampling_s": round(t_world, 4),
                   "vectorised_s": round(t_fast, 4), "reference_s": round(t_ref, 4),
                   "expected_spread": round(res.expected_spread, 3),
                   "ci": [round(x, 3) for x in res.confidence_interval],
                   "reference_spread": round(ref.expected_spread, 3)}
            raw["runs"].append(row)
            rows.append(row)

    from graphiq_engine.engine import CoverageState  # noqa: E402

    def celf(R):
        st = CoverageState(E.worlds(R, 101))
        gains = [st.gain(i) for i in range(E.cg.n)]
        return max(gains)

    raw["celf_initial_gains_s"] = {R: round(timed(lambda: celf(R), repeat=1)[0], 3) for R in (200, 500, 1000)}

    print(f"Dataset {bundle.dataset_version}: {E.cg.n} nodes, {E.cg.m} edges\n")
    print("| simulations | seeds | world sampling (s, once) | vectorised (s) | reference frontier (s) | sigma (vectorised) | 95% CI | sigma (reference) |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['simulations']} | {r['seeds']} | {r['world_sampling_s']} | {r['vectorised_s']} | {r['reference_s']} | "
              f"{r['expected_spread']} | {r['ci']} | {r['reference_spread']} |")
    print("\nSingleton gains for all creators (CELF start):", raw["celf_initial_gains_s"])
    print("\nJSON:", json.dumps(raw))


if __name__ == "__main__":
    main()
