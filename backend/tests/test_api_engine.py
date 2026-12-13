"""Optimization, comparison, evaluation and NLP contracts."""
import pathlib

import pytest

ENDPOINTS = {
    "blii": "optimize", "greedy": "optimize/greedy", "celf": "optimize/celf", "celf_pp": "optimize/celf-plus-plus",
    "community": "optimize/community", "prefilter_celf": "optimize/prefilter-celf",
    "growth_recency": "optimize/growth-recency",
}
CONTRACT = {"algorithm", "implementation_type", "selected_influencers", "seed_ids", "total_cost", "remaining_budget",
            "expected_ic_spread", "spread_percentage", "cost_per_activated_node", "marginal_gain_history",
            "execution_time_ms", "dataset_hash"}


def test_single_spread_implementation():
    root = pathlib.Path(__file__).resolve().parents[1]
    src = "".join(p.read_text() for p in [root / "main.py", *root.glob("services/*.py"), *root.glob("routes/*.py")])
    assert "_eval_spread" not in src and "1.0 - 0.5" not in src and "random.random()" not in src


@pytest.mark.parametrize("key,path", list(ENDPOINTS.items()))
def test_optimizer_common_contract(client, key, path):
    d = client.post(f"/api/v1/{path}", json={"budget": 30000}).json()
    assert CONTRACT <= set(d) and d["algorithm"] == key
    assert d["seed_ids"] == [s["influencer_id"] for s in d["selected_influencers"]]
    assert d["seed_count"] == len(d["seed_ids"])
    assert d["total_cost"] == pytest.approx(sum(s["cost"] for s in d["selected_influencers"]), abs=0.05)
    assert d["remaining_budget"] == pytest.approx(30000 - d["total_cost"], abs=0.05) and d["total_cost"] <= 30000
    assert d["marginal_gain_history"] == [s["marginal_gain"] for s in d["selected_influencers"]]
    assert d["seed_count"] <= d["expected_ic_spread"] <= d["evaluation"]["eligible_node_count"]
    assert d["cost_per_activated_node"] == pytest.approx(d["total_cost"] / d["expected_ic_spread"], rel=1e-3)
    for s in d["selected_influencers"]:
        assert s["marginal_gain"] >= 0
        assert s["remaining_budget_after"] == pytest.approx(s["remaining_budget_before"] - s["cost"], abs=0.02)
    for legacy in ("total_spent", "total_estimated_audience_reach", "optimized_seed_roster", "spread",
                   "seeds_selected_count", "budget_allocated"):
        assert legacy not in d  # one name per concept
    assert "GraphSAGE" not in d["algorithm_name"] and "GNN" not in d["algorithm_name"]


def test_compare_includes_every_optimizer_with_one_methodology(client):
    d = client.post("/api/v1/optimize/compare", json={"budget": 20000}).json()
    assert d["algorithms"] == list(ENDPOINTS) and set(d["results"]) == set(ENDPOINTS)
    ev = {(r["evaluation"]["simulation_count"], r["evaluation"]["random_seed"], r["dataset_hash"])
          for r in d["results"].values()}
    assert len(ev) == 1
    ranked = [d["results"][k]["expected_ic_spread"] for k in d["ranking_by_expected_spread"]]
    assert ranked == sorted(ranked, reverse=True)


def test_compare_subset_and_unknown_algorithm(client):
    d = client.post("/api/v1/optimize/compare", json={"budget": 20000, "algorithms": ["celf", "blii"]}).json()
    assert d["algorithms"] == ["celf", "blii"]
    assert client.post("/api/v1/optimize/compare", json={"algorithms": ["nope"]}).status_code == 422
    assert client.post("/api/v1/optimize/compare", json={"algorithms": []}).status_code == 422


def test_deprecated_paths_run_renamed_methods(client):
    a = client.post("/api/v1/optimize/graphsage-celf", json={"budget": 20000}).json()
    b = client.post("/api/v1/optimize/temporal-gnn", json={"budget": 20000}).json()
    assert a["algorithm"] == "prefilter_celf" and a["deprecated_path"] == "/api/v1/optimize/prefilter-celf"
    assert b["algorithm"] == "growth_recency"


@pytest.mark.parametrize("body", [
    {"budget": 0}, {"budget": -5}, {"budget": 1e12}, {"budget": "lots"}, {"budget": 1000, "max_seeds": 0},
    {"budget": 1000, "candidate_fraction": 0}, {"budget": 1000, "unknown_field": 1},
    {"budget": 1000, "niche_filter": "tiktok"}, {"budget": 1000, "industry_filter": "agriculture"},
    {"budget": 1000, "community_allocation": "random"},
])
def test_invalid_optimization_requests(client, body):
    assert client.post("/api/v1/optimize/celf", json=body).status_code == 422


def test_filters_and_options(client):
    r = client.post("/api/v1/optimize/celf", json={"budget": 30000, "industry_filter": "FinTech", "max_seeds": 5}).json()
    assert r["seed_count"] <= 5 and all(s["industry"] == "FinTech" for s in r["selected_influencers"])
    r = client.post("/api/v1/optimize/community", json={"budget": 30000, "max_seeds_per_community": 1}).json()
    comms = [s["community_id"] for s in r["selected_influencers"]]
    assert len(comms) == len(set(comms))
    r = client.post("/api/v1/optimize/celf", json={"budget": 30000, "niche_filter": "all"}).json()
    assert r["seed_count"] > 0
    tiny = client.post("/api/v1/optimize/celf", json={"budget": 1}).json()
    assert tiny["seed_count"] == 0 and tiny["message"] and tiny["cost_per_activated_node"] is None


def test_monte_carlo_contract(client):
    body = {"seed_ids": ["user_1", "user_2", "user_3"], "num_simulations": 300, "random_seed": 9}
    a = client.post("/api/v1/evaluate/monte-carlo", json=body).json()
    b = client.post("/api/v1/evaluate/monte-carlo", json=body).json()
    for k in ("seed_ids", "expected_spread", "standard_deviation", "confidence_interval", "simulation_count",
              "spread_percentage", "random_seed", "dataset_hash"):
        assert k in a
    for dup in ("mean_influence_spread", "estimated_spread", "amplification_factor", "spread_multiplier",
                "confidence_interval_95", "seeds_evaluated", "num_simulations"):
        assert dup not in a
    assert a["expected_spread"] == b["expected_spread"] and a["cascade_distribution"] == b["cascade_distribution"]
    assert a["spread_percentage"] == pytest.approx(100 * a["expected_spread"] / a["eligible_node_count"], abs=1e-3)


@pytest.mark.parametrize("body,code", [
    ({"seed_ids": ["nope"]}, 422), ({"seed_ids": []}, 422), ({"seed_ids": ["user_1"], "num_simulations": 9}, 422),
    ({"seed_ids": ["user_1"], "num_simulations": 501}, 422), ({"seed_ids": [" "]}, 422),
    ({"seed_ids": ["user_1"], "random_seed": -1}, 422), ({"seed_ids": ["user_1"], "num_simulations": 10}, 200),
    ({"seed_ids": ["user_1"], "num_simulations": 500}, 200),
])
def test_monte_carlo_validation(client, body, code):
    assert client.post("/api/v1/evaluate/monte-carlo", json=body).status_code == code


def test_marginal_gain(client):
    d = client.post("/api/v1/evaluate/marginal-gain",
                    json={"seed_ids": ["user_1", "user_2"], "candidate_id": "user_3", "num_simulations": 300}).json()
    assert d["marginal_gain"] >= 0
    assert d["marginal_gain"] == pytest.approx(d["spread_with"] - d["spread_without"], abs=1e-3)
    assert client.post("/api/v1/evaluate/marginal-gain", json={"candidate_id": "zzz"}).status_code == 422


def test_engine_info(client):
    info = client.get("/api/v1/engine/info").json()
    assert info["probability_model"]["overlap_adjustment"] == "none" and info["eligible_node_count"] == 4500


NLP_ITEM_FIELDS = {"influencer_id", "name", "niche", "industry", "keyword_relevance_score",
                   "semantic_similarity_score", "sentiment_score", "final_relevance_score", "matched_keywords",
                   "explanation", "account_active"}


def _rel(client, **body):
    return client.post("/api/v1/nlp/score-relevance", json=body)


def test_nlp_capabilities_report_no_text(client):
    d = client.get("/api/v1/nlp/capabilities").json()
    assert d["capabilities"]["sentiment"]["available"] is False
    assert d["capabilities"]["semantic_similarity"]["available"] is False
    assert not any(r["available"] for r in d["text_inventory"])
    assert d["column_types"]["nodes"]["influencer_name"].startswith("placeholder")
    assert "Payments" in d["niches"] and d["vocabulary"]["phrases"] > 100


def test_relevance_contract_and_traceability(client, app_state):
    d = _rel(client, keywords=["UPI", "checkout"], top_n=5).json()
    assert d["total_matches"] > 0 and len(d["items"]) == 5
    G = app_state.bundle.graph
    for i, it in enumerate(d["items"], 1):
        assert NLP_ITEM_FIELDS <= set(it) and it["rank"] == i
        assert it["sentiment_score"] is None and it["semantic_similarity_score"] is None
        assert it["final_relevance_score"] == it["keyword_relevance_score"] == 0.85
        assert it["niche"] == G.nodes[it["influencer_id"]]["niche"] == "Payments"
        assert it["matched_keywords"] == ["UPI", "checkout"] and "niche synonym" in it["explanation"]
    assert d["capabilities"]["sentiment"]["available"] is False and "no bios" in d["note"]
    assert d["final_weights"] == {"keyword_relevance": 1.0}


def test_threshold_changes_result_set(client):
    body = dict(keywords=["UPI", "quantum computing"], top_n=100)  # Payments creators score 0.425
    low = _rel(client, **body, min_score=0.4).json()
    high = _rel(client, **body, min_score=0.7).json()
    assert low["total_matches"] > 0 and all(i["final_relevance_score"] >= 0.4 for i in low["items"])
    assert high["total_matches"] == 0 and high["items"] == [] and high["excluded_below_threshold"] > 0
    assert high["message"]
    mixed = _rel(client, keywords=["payments"], industries=["FinTech"], top_n=100, min_score=0.7).json()
    assert mixed["items"] and all(i["final_relevance_score"] >= 0.7 for i in mixed["items"])


def test_unrelated_and_generic_keywords_return_nothing(client):
    d = _rel(client, keywords=["creator", "instagram", "brand ambassador"]).json()
    assert d["total_matches"] == 0 and d["items"] == []
    assert set(d["query"]["ignored_terms"]) == {"creator", "brand ambassador"}
    assert d["query"]["unmatched_keywords"] == ["instagram"] and "Nothing in the request" in d["message"]


def test_multiple_industries(client):
    d = _rel(client, industries=["FinTech", "Cybersecurity"], top_n=100).json()
    assert {i["industry"] for i in d["items"]} <= {"FinTech", "Cybersecurity"}
    k = _rel(client, keywords=["LLM", "zero trust"], top_n=100).json()
    assert {i["niche"] for i in k["items"]} == {"Generative AI", "Cloud Security"}
    assert all(i["final_relevance_score"] == 0.425 for i in k["items"])


def test_inactive_creators(client, app_state):
    G = app_state.bundle.graph
    on = _rel(client, niches=["Payments"], top_n=100).json()
    off = _rel(client, niches=["Payments"], top_n=100, active_only=False).json()
    assert all(i["account_active"] for i in on["items"])
    # niche filter also scores sibling FinTech niches (0.5), so every inactive FinTech creator is excluded
    n_inactive = sum(1 for v in G.nodes() if G.nodes[v]["industry"] == "FinTech" and not G.nodes[v]["account_active"])
    assert on["excluded_inactive"] == n_inactive > 0
    assert off["total_matches"] == on["total_matches"] + n_inactive


def test_brief_text_and_tie_break(client):
    d = _rel(client, niches=["Talent Acquisition"], campaign_name="Campus 2027",
             campaign_description="Employer branding push for campus hiring season", top_n=10,
             tie_break="followers").json()
    assert d["query"]["campaign_text_terms"] and set(d["component_weights"]) == {"niche_filter", "campaign_text"}
    vals = [i["tie_break_value"] for i in d["items"]]
    assert vals == sorted(vals, reverse=True)  # equal scores ordered by the tie-break key
    assert all(i["matched_text_terms"] for i in d["items"])


@pytest.mark.parametrize("body", [
    {}, {"keywords": []}, {"keywords": [""]}, {"keywords": ["  "]}, {"keywords": ["x" * 51]},
    {"niches": ["tiktok"]}, {"industries": ["agriculture"]}, {"niches": ["Payments"], "industries": ["Cybersecurity"]},
    {"keywords": ["x"], "min_score": 1.5}, {"keywords": ["x"], "top_n": 0}, {"keywords": ["x"], "top_n": 101},
    {"keywords": ["x"], "tie_break": "random"}, {"query_keywords": ["payments"]}, {"niches": ["all"]},
])
def test_relevance_validation(client, body):
    assert _rel(client, **body).status_code == 422


def test_campaign_ranking_uses_relevance_threshold(client):
    c = client.post("/api/v1/nlp/campaign-ranking", json={"keywords": ["llm", "security"], "top_n": 10,
                                                          "min_score": 0.3}).json()
    scores = [i["campaign_score"] for i in c["items"]]
    assert scores == sorted(scores, reverse=True) and [i["rank"] for i in c["items"]] == list(range(1, len(scores) + 1))
    assert all(i["final_relevance_score"] >= 0.3 and i["sentiment_score"] is None for i in c["items"])


# ---------------------------------------------------------------- locked seeds / eligibility (Phase 7)
def _cheap_active(app_state, n=2, inactive=False):
    G = app_state.bundle.graph
    pool = sorted((G.nodes[v]["cost_quote"], v) for v in G.nodes()
                  if bool(G.nodes[v]["account_active"]) != inactive)
    return [v for _, v in pool[:n]]


@pytest.mark.parametrize("key,path", list(ENDPOINTS.items()))
def test_locked_seeds_are_a_real_constraint(client, app_state, key, path):
    locked = _cheap_active(app_state, 2)
    d = client.post(f"/api/v1/{path}", json={"budget": 30000, "locked_seed_ids": locked}).json()
    assert d["seed_ids"][:2] == locked, key
    assert len(set(d["seed_ids"])) == len(d["seed_ids"])
    assert d["total_cost"] <= 30000 + 0.01
    rows = d["selected_influencers"]
    assert [r["locked"] for r in rows[:2]] == [True, True] and not any(r["locked"] for r in rows[2:])
    assert rows[0]["selection_reason"].startswith("locked")
    assert d["details"]["locked_seed_ids"] == locked
    assert all(r["pagerank"] is not None and r["influence_score"] is not None for r in rows)


def test_locked_seed_validation(client, app_state):
    G = app_state.bundle.graph
    inactive = _cheap_active(app_state, 1, inactive=True)
    priciest = max(G.nodes(), key=lambda v: G.nodes[v]["cost_quote"])
    for body in ({"budget": 30000, "locked_seed_ids": ["nope"]},
                 {"budget": 30000, "locked_seed_ids": inactive},
                 {"budget": 10, "locked_seed_ids": [priciest]},
                 {"budget": 30000, "locked_seed_ids": _cheap_active(app_state, 3), "max_seeds": 2},
                 {"budget": 30000, "locked_seed_ids": ["user_1", "user_1"]}):
        assert client.post("/api/v1/optimize/celf", json=body).status_code == 422, body
    ok = client.post("/api/v1/optimize/celf", json={"budget": 30000, "locked_seed_ids": inactive,
                                                     "active_only": False}).json()
    assert ok["seed_ids"][0] == inactive[0]


def test_max_seeds_counts_locked(client, app_state):
    locked = _cheap_active(app_state, 2)
    for path in ("optimize/celf", "optimize/greedy", "optimize/celf-plus-plus"):
        d = client.post(f"/api/v1/{path}", json={"budget": 50000, "locked_seed_ids": locked, "max_seeds": 3}).json()
        assert d["seed_count"] <= 3 and d["seed_ids"][:2] == locked


def test_active_only_false_widens_eligibility(client):
    on = client.post("/api/v1/optimize/celf", json={"budget": 20000}).json()
    off = client.post("/api/v1/optimize/celf", json={"budget": 20000, "active_only": False}).json()
    assert on["details"]["active_only"] is True and off["details"]["active_only"] is False
    assert all(r["account_active"] for r in on["selected_influencers"])
    assert off["details"]["candidates"] >= on["details"]["candidates"]
