"""Campaign relevance engine: vocabulary, matching rules, labelled ranking quality, text audit."""
import json
import math
import pathlib

import pandas as pd
import pytest

from graphiq_nlp import (
    QueryError,
    RelevanceEngine,
    VocabularyError,
    capabilities,
    classify_columns,
    coverage_problems,
    load_vocabulary,
    text_inventory,
)
from graphiq_nlp.evaluation import evaluate_case, ndcg_at_k, precision_at_k, recall_at_k, summarise
from graphiq_nlp.text import tokens

ROOT = pathlib.Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests" / "fixtures" / "nlp_labelled_queries.json").read_text())["cases"]


@pytest.fixture(scope="module")
def vocab():
    return load_vocabulary()


@pytest.fixture(scope="module")
def engine(vocab):
    return RelevanceEngine(vocab)


@pytest.fixture(scope="module")
def nodes():
    return pd.read_csv(ROOT / "b2b_nodes.csv")


def score(engine, niche, **query):
    q = engine.parse(**query)
    return engine.score_profile(q, niche, engine.vocab.industry_of(niche)) if q.components else None


# ---------------------------------------------------------------- vocabulary
def test_vocabulary_covers_dataset(vocab, nodes):
    assert coverage_problems(vocab, nodes["niche"], nodes["industry"]) == []


def test_vocabulary_rejects_ambiguous_phrase(tmp_path):
    data = json.loads((ROOT / "graphiq_nlp" / "vocabulary.json").read_text())
    data["niches"]["Data Engineering"]["synonyms"].append("pipeline generation")  # already Demand Generation
    p = tmp_path / "v.json"
    p.write_text(json.dumps(data))
    with pytest.raises(VocabularyError, match="maps to both"):
        load_vocabulary(str(p))


def test_vocabulary_rejects_generic_only_phrase(tmp_path):
    data = json.loads((ROOT / "graphiq_nlp" / "vocabulary.json").read_text())
    data["niches"]["Payments"]["synonyms"].append("creator")
    p = tmp_path / "v.json"
    p.write_text(json.dumps(data))
    with pytest.raises(VocabularyError, match="generic"):
        load_vocabulary(str(p))


def test_normalisation():
    assert tokens("CI/CD & Kubernetes Payments") == ["ci", "cd", "and", "kubernete", "payment"]
    assert tokens("The payments", stopwords=["the"]) == ["payment"]


# ---------------------------------------------------------------- matching rules
def test_generic_word_creator_never_matches(engine):
    q = engine.parse(keywords=["creator", "instagram creator"])
    assert q.ignored_terms == ["creator"] and q.unmatched_keywords == ["instagram creator"]
    assert all(not ms for ms in q.keyword_matches.values())


def test_no_substring_matching(engine):
    # "ai" is inside "chain"; "data" inside nothing relevant here
    p = score(engine, "Supply Chain Analytics", keywords=["ai"])
    assert p.keyword_relevance_score == 0
    assert score(engine, "Generative AI", keywords=["ai"]).keyword_relevance_score == pytest.approx(0.7)


def test_exact_niche_and_synonym_strengths(engine, vocab):
    s = vocab.strengths
    assert score(engine, "Payments", keywords=["Payments"]).keyword_relevance_score == s["niche_exact"]
    assert score(engine, "Payments", keywords=["UPI"]).keyword_relevance_score == s["niche_synonym"]
    assert score(engine, "Digital Lending", keywords=["fintech"]).keyword_relevance_score == s["industry"]
    assert score(engine, "Digital Lending", keywords=["UPI"]).keyword_relevance_score == 0


def test_longest_phrase_wins(engine):
    q = engine.parse(keywords=["cloud security"])
    assert [(m.target, m.kind) for m in q.keyword_matches["cloud security"]] == [("Cloud Security", "niche_exact")]


def test_partial_keyword_is_averaged(engine):
    p = score(engine, "Payments", keywords=["UPI", "quantum computing"])
    assert p.keyword_relevance_score == pytest.approx(0.85 / 2)
    assert p.matched_keywords == ["UPI"] and p.unmatched_keywords == ["quantum computing"]


def test_partial_word_overlap(engine, vocab):
    p = score(engine, "Machine Learning", keywords=["machine"])
    assert p.keyword_relevance_score == pytest.approx(vocab.strengths["partial_overlap"] / 2)


def test_filters_and_sibling_niche(engine, vocab):
    assert score(engine, "Payments", niches=["payments"]).keyword_relevance_score == 1.0
    assert score(engine, "WealthTech", niches=["payments"]).keyword_relevance_score == vocab.strengths["sibling_niche"]
    assert score(engine, "Cloud Security", niches=["payments"]).keyword_relevance_score == 0
    assert score(engine, "Cloud Security", industries=["security"]).keyword_relevance_score == 1.0


def test_weights_renormalise_over_supplied_components(engine, vocab):
    q = engine.parse(keywords=["upi"], niches=["Payments"])
    w = vocab.component_weights
    assert q.components == pytest.approx({"niche_filter": w["niche_filter"] / (w["niche_filter"] + w["keywords"]),
                                          "keywords": w["keywords"] / (w["niche_filter"] + w["keywords"])})
    assert sum(q.components.values()) == pytest.approx(1.0)


def test_text_without_vocabulary_terms_is_not_counted(engine):
    q = engine.parse(keywords=["payments"], campaign_description="An exciting launch for everyone")
    assert q.text_supplied and not q.text_matches and "campaign_text" not in q.components


def test_query_errors(engine):
    with pytest.raises(QueryError, match="Unknown niche"):
        engine.parse(niches=["tiktok"])
    with pytest.raises(QueryError, match="Unknown industry"):
        engine.parse(industries=["agriculture"])
    with pytest.raises(QueryError, match="do not belong"):
        engine.parse(niches=["Payments"], industries=["Cybersecurity"])


def test_explanation_traces_every_component(engine):
    p = score(engine, "Payments", keywords=["upi"], niches=["Payments"],
              campaign_description="UPI checkout for neobanks")
    for frag in ("keyword 'upi'", "requested niche Payments", "campaign text", "Weighted:"):
        assert frag in p.explanation
    assert set(p.breakdown) == {"keywords", "niche_filter", "campaign_text"}


def test_final_score_ignores_unavailable_signals(engine):
    final, w = engine.final_score(0.6)
    assert final == 0.6 and w == {"keyword_relevance": 1.0}


# ---------------------------------------------------------------- labelled evaluation
def test_metric_functions():
    ranked = ["a", "b", "c", "d"]
    assert precision_at_k(ranked, {"a", "c"}, 2) == 0.5
    assert recall_at_k(ranked, {"a", "c", "z"}, 4) == pytest.approx(2 / 3)
    assert ndcg_at_k(["a", "b"], {"a": 2, "b": 1}, 2) == pytest.approx(1.0)
    assert ndcg_at_k(["b", "a"], {"a": 2, "b": 1}, 2) < 1.0


@pytest.mark.parametrize("case", [c for c in CASES if c["category"] == "unrelated"], ids=lambda c: c["id"])
def test_unrelated_queries_return_nothing(engine, nodes, case):
    assert evaluate_case(engine, nodes, case)["returned_anything"] is False


@pytest.mark.parametrize("case", [c for c in CASES if c["labels"] and c["category"] != "known_gap"],
                         ids=lambda c: c["id"])
def test_labelled_case_top_result_is_relevant(engine, nodes, case):
    r = evaluate_case(engine, nodes, case)
    assert r["top_niche_grade"] == 2
    assert r["niche"]["NDCG@5"] >= 0.8
    assert r["creator"]["P@10"] == 1.0


def test_known_gaps_are_reported_not_faked(engine, nodes):
    gaps = [evaluate_case(engine, nodes, c) for c in CASES if c["category"] == "known_gap"]
    # paraphrases outside the vocabulary return nothing rather than unrelated creators
    assert all(g["returned_niches"] == [] for g in gaps)


def test_summary_metrics(engine, nodes):
    s = summarise([evaluate_case(engine, nodes, c) for c in CASES if c["category"] != "known_gap"])
    assert s["niche_level"]["P@1"] == 1.0 and s["niche_level"]["NDCG@3"] >= 0.9
    assert s["creator_level"]["P@10"] == 1.0
    assert not any(math.isnan(v) for v in s["niche_level"].values())


# ---------------------------------------------------------------- text audit
def test_dataset_has_no_text_so_semantic_and_sentiment_unavailable(nodes):
    edges = pd.read_csv(ROOT / "b2b_edges.csv")
    inv = text_inventory(nodes, edges)
    assert {r["category"] for r in inv} == {"influencer_profiles", "posts", "interaction_messages",
                                            "campaign_descriptions", "comments", "reviews", "industry_descriptions"}
    assert not any(r["available"] for r in inv)
    caps = capabilities(inv)
    assert caps["sentiment"]["available"] is False and caps["semantic_similarity"]["available"] is False
    assert caps["keyword_relevance"]["available"] is True
    types = classify_columns(nodes)
    assert types["influencer_name"].startswith("placeholder")
    assert types["engagement_rate"].startswith("numeric")


def test_audit_detects_real_text_when_present(nodes):
    edges = pd.read_csv(ROOT / "b2b_edges.csv").head(50).copy()
    edges["message"] = [f"Thanks for the great webinar on payments, message number {i} was useful" for i in range(50)]
    caps = capabilities(text_inventory(nodes, edges))
    # text exists, but no sentiment model is configured: still unavailable, with a different reason
    assert caps["sentiment"]["available"] is False and "no sentiment model" in caps["sentiment"]["reason"]
