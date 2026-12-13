"""Evaluate campaign-relevance ranking on the hand-labelled briefs.

    python benchmarks/evaluate_nlp.py            # table
    python benchmarks/evaluate_nlp.py --json     # machine-readable
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pandas as pd  # noqa: E402

from graphiq_nlp import RelevanceEngine, load_vocabulary  # noqa: E402
from graphiq_nlp.evaluation import evaluate_case, summarise  # noqa: E402


def main():
    nodes = pd.read_csv(os.path.join(ROOT, "b2b_nodes.csv"))
    cases = json.load(open(os.path.join(ROOT, "tests", "fixtures", "nlp_labelled_queries.json")))["cases"]
    eng = RelevanceEngine(load_vocabulary())
    results = [evaluate_case(eng, nodes, c) for c in cases]
    summary = summarise([r for r in results if r["category"] != "known_gap"])
    gaps = summarise([r for r in results if r["category"] == "known_gap"])
    if "--json" in sys.argv:
        print(json.dumps({"results": results, "summary": summary, "known_gaps": gaps}, indent=2, default=str))
        return
    f = lambda x: "  -  " if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.2f}"
    print(f"{'case':28s} {'cat':20s} nP@1  nR@3  nNDCG@3  cP@10 cNDCG@10 cP@100 returned_niches")
    for r in results:
        if "niche" not in r:
            print(f"{r['id']:28s} {r['category']:20s} (no relevant niches; returned anything: {r['returned_anything']})")
            continue
        n, c = r["niche"], r["creator"]
        print(f"{r['id']:28s} {r['category']:20s} {f(n['P@1'])}  {f(n['R@3'])}  {f(n['NDCG@3'])}     "
              f"{f(c['P@10'])} {f(c['NDCG@10'])}    {f(c['P@100'])}  {', '.join(r['returned_niches'][:4])}")
    print("\nMean over graded cases (excluding known gaps):", json.dumps(summary, indent=1))
    print("Known gaps (vocabulary does not cover these phrasings):", json.dumps(gaps, indent=1))


if __name__ == "__main__":
    main()
