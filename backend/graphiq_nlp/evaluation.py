"""
Ranking-quality evaluation for the relevance engine.

Labels are graded relevance judgements per niche (2 = what the campaign is
about, 1 = acceptable neighbour, absent = 0), written by hand in
tests/fixtures/nlp_labelled_queries.json without looking at engine output.
Creators inherit the grade of their niche.

Because the dataset has no per-creator text, every creator in a niche gets
the same score; the niche-level ranking is therefore the primary view, and
creator-level metrics are reported at the depths a campaign would use.

  Precision@K = |relevant ∩ top K| / K           (relevant = grade 2)
  Recall@K    = |relevant ∩ top K| / |relevant|
  NDCG@K      = DCG@K / IDCG@K with gain 2^grade - 1 and log2(rank+1) discount
"""
from __future__ import annotations

import math
from typing import Dict, List, Sequence

import pandas as pd

from .relevance import RelevanceEngine


def precision_at_k(ranked: Sequence[str], relevant: set, k: int) -> float:
    if k <= 0:
        return 0.0
    return sum(1 for x in ranked[:k] if x in relevant) / k


def recall_at_k(ranked: Sequence[str], relevant: set, k: int) -> float:
    if not relevant:
        return float("nan")
    return sum(1 for x in ranked[:k] if x in relevant) / len(relevant)


def ndcg_at_k(ranked: Sequence[str], grades: Dict[str, int], k: int) -> float:
    def dcg(items):
        return sum((2 ** grades.get(x, 0) - 1) / math.log2(i + 2) for i, x in enumerate(items[:k]))
    ideal = sorted(grades, key=lambda x: -grades[x])
    idcg = dcg(ideal)
    return dcg(list(ranked)) / idcg if idcg > 0 else float("nan")


def rank_creators(engine: RelevanceEngine, nodes: pd.DataFrame, query: dict, active_only: bool = True) -> List[str]:
    q = engine.parse(**query)
    if not q.components:
        return []
    cache, rows = {}, []
    for r in nodes.itertuples(index=False):
        if active_only and not bool(r.account_active):
            continue
        key = (r.niche, r.industry)
        if key not in cache:
            cache[key] = engine.final_score(engine.score_profile(q, *key).keyword_relevance_score)[0]
        if cache[key] > 0:
            rows.append((-cache[key], r.influencer_id))
    rows.sort()
    return [v for _, v in rows]


def rank_niches(engine: RelevanceEngine, query: dict) -> List[str]:
    q = engine.parse(**query)
    if not q.components:
        return []
    v = engine.vocab
    scored = [(engine.score_profile(q, n, v.industry_of(n)).keyword_relevance_score, n) for n in v.niches]
    return [n for s, n in sorted(scored, key=lambda t: (-t[0], t[1])) if s > 0]


def evaluate_case(engine: RelevanceEngine, nodes: pd.DataFrame, case: dict,
                  creator_ks=(10, 50, 100), niche_ks=(1, 3, 5)) -> dict:
    grades_n: Dict[str, int] = case.get("labels", {})
    rel_n = {n for n, g in grades_n.items() if g >= 2}
    niches = rank_niches(engine, case["query"])
    out = {"id": case["id"], "category": case["category"], "returned_niches": niches}
    if not rel_n:
        out["returned_anything"] = bool(niches)
        return out
    out["niche"] = {f"P@{k}": precision_at_k(niches, rel_n, k) for k in niche_ks}
    out["niche"].update({f"R@{k}": recall_at_k(niches, rel_n, k) for k in niche_ks})
    out["niche"].update({f"NDCG@{k}": ndcg_at_k(niches, grades_n, k) for k in niche_ks})
    active = nodes[nodes["account_active"].astype(bool)]
    grades_c = {v: grades_n[n] for v, n in zip(active["influencer_id"], active["niche"]) if n in grades_n}
    rel_c = {v for v, g in grades_c.items() if g >= 2}
    creators = rank_creators(engine, nodes, case["query"])
    out["creator"] = {f"P@{k}": precision_at_k(creators, rel_c, k) for k in creator_ks}
    out["creator"].update({f"R@{k}": recall_at_k(creators, rel_c, k) for k in creator_ks})
    out["creator"].update({f"NDCG@{k}": ndcg_at_k(creators, grades_c, k) for k in creator_ks})
    out["creator"]["relevant"] = len(rel_c)
    out["creator"]["returned"] = len(creators)
    out["top_niche_grade"] = grades_n.get(niches[0], 0) if niches else None
    return out


def summarise(results: List[dict]) -> dict:
    scored = [r for r in results if "niche" in r]
    def mean(level, key):
        vals = [r[level][key] for r in scored if not math.isnan(r[level][key])]
        return round(sum(vals) / len(vals), 4) if vals else None
    keys_n = list(scored[0]["niche"]) if scored else []
    keys_c = [k for k in (scored[0]["creator"] if scored else {}) if "@" in k]
    return {"cases": len(results), "graded_cases": len(scored),
            "niche_level": {k: mean("niche", k) for k in keys_n},
            "creator_level": {k: mean("creator", k) for k in keys_c}}
