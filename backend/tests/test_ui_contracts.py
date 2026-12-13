"""
UI audit — backend contract corrections the redesigned frontend needs.
No calculation changed: these add a search filter, a per-algorithm failure
report and an active-creator count.
"""
import pytest
from fastapi.testclient import TestClient

from graphiq_opt.algorithms import OPTIMIZERS


# ── rankings search ────────────────────────────────────────────────────────
def test_search_filters_by_id_and_name_case_insensitively(client, app_state):
    G = app_state.bundle.graph
    full = client.get("/api/v1/analytics/rankings", params={"rank_by": "pagerank", "page_size": 200}).json()
    target = full["items"][7]
    by_id = client.get("/api/v1/analytics/rankings",
                       params={"rank_by": "pagerank", "search": target["influencer_id"].upper()}).json()
    assert target["influencer_id"] in [i["influencer_id"] for i in by_id["items"]]
    for it in by_id["items"]:
        assert target["influencer_id"].lower() in it["influencer_id"].lower() or \
            target["influencer_id"].lower() in (it["name"] or "").lower()
    name = G.nodes[target["influencer_id"]]["influencer_name"]
    by_name = client.get("/api/v1/analytics/rankings", params={"rank_by": "pagerank", "search": name.lower(),
                                                               "page_size": 200}).json()
    assert target["influencer_id"] in [i["influencer_id"] for i in by_name["items"]]
    assert by_name["filters"]["search"] == name.lower().strip()


def test_search_keeps_metrics_and_global_rank_and_positions_are_local(client):
    q = "user_10"
    out = client.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "search": q,
                                                          "page_size": 200}).json()
    assert out["total"] == len(out["items"]) > 0
    assert [i["position"] for i in out["items"]] == list(range(1, out["total"] + 1))
    vals = [i["value"] for i in out["items"]]
    assert vals == sorted(vals, reverse=True)
    full = {}
    first = client.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "page_size": 200}).json()
    for page in range(1, first["pages"] + 1):
        for i in client.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "page_size": 200,
                                                                 "page": page}).json()["items"]:
            full[i["influencer_id"]] = i
    for it in out["items"]:
        assert it["global_rank"] == full[it["influencer_id"]]["global_rank"]   # search never re-ranks
        assert it["value"] == full[it["influencer_id"]]["value"]


def test_search_combines_with_community_and_no_match_is_empty(client, app_state):
    cid = next(c for c, info in app_state.analytics.community_info.items() if info["size"] > 5)
    members = client.get("/api/v1/analytics/rankings", params={"community_id": cid, "page_size": 200,
                                                              "active_only": False}).json()["items"]
    one = members[0]["influencer_id"]
    out = client.get("/api/v1/analytics/rankings", params={"community_id": cid, "search": one,
                                                          "active_only": False}).json()
    assert all(i["community_id"] == cid for i in out["items"]) and one in [i["influencer_id"] for i in out["items"]]
    none = client.get("/api/v1/analytics/rankings", params={"search": "zz-no-such-creator"}).json()
    assert none["total"] == 0 and none["items"] == []
    assert client.get("/api/v1/analytics/rankings", params={"search": "x" * 101}).status_code == 422


# ── comparison reports failed algorithms separately ────────────────────────
def test_one_failing_optimizer_is_reported_not_hidden(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("internal detail that must not leak")
    monkeypatch.setitem(OPTIMIZERS, "community", boom)
    r = client.post("/api/v1/optimize/compare", json={"budget": 15000})
    assert r.status_code == 200
    body = r.json()
    assert set(body["failures"]) == {"community"}
    assert "internal detail" not in r.text
    assert "community" not in body["results"] and "community" not in body["ranking_by_expected_spread"]
    assert len(body["results"]) == 6
    ranked = [body["results"][k]["expected_ic_spread"] for k in body["ranking_by_expected_spread"]]
    assert ranked == sorted(ranked, reverse=True)


def test_complete_comparison_has_no_failures(client):
    body = client.post("/api/v1/optimize/compare", json={"budget": 8000, "algorithms": ["blii", "celf"]}).json()
    assert body["failures"] == {} and set(body["results"]) == {"blii", "celf"}


def test_all_optimizers_failing_is_an_error(client, monkeypatch):
    for k in list(OPTIMIZERS):
        monkeypatch.setitem(OPTIMIZERS, k, lambda *a, **k2: (_ for _ in ()).throw(RuntimeError("x")))
    c = TestClient(client.app, raise_server_exceptions=False)
    r = c.post("/api/v1/optimize/compare", json={"budget": 8000}, headers=client.headers)
    assert r.status_code == 500 and r.json()["detail"] == "Internal server error."


def test_invalid_request_still_fails_the_whole_comparison(client):
    r = client.post("/api/v1/optimize/compare", json={"budget": 8000, "locked_seed_ids": ["ghost"]})
    assert r.status_code == 422


# ── dashboard summary ──────────────────────────────────────────────────────
def test_dashboard_reports_active_creators(client, app_state):
    G = app_state.bundle.graph
    net = client.get("/api/v1/dashboard/summary", params={"top": 8}).json()["network"]
    assert net["active_nodes"] == sum(1 for _, a in G.nodes(data=True) if a.get("account_active"))
    assert net["num_nodes"] == G.number_of_nodes() and 0 < net["active_nodes"] < net["num_nodes"]


def test_degree_centrality_exposed_and_sortable(client):
    r = client.get("/api/v1/analytics/rankings", params={"rank_by": "degree_centrality", "page_size": 5})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert items and all(i["degree_centrality"] is not None for i in items)
    vals = [i["degree_centrality"] for i in items]
    assert vals == sorted(vals, reverse=True)
    assert all(i["value"] == pytest.approx(i["degree_centrality"], abs=1e-6) for i in items)
    r2 = client.get("/api/v1/analytics/rankings", params={"rank_by": "pagerank", "page_size": 3})
    assert all("degree_centrality" in i for i in r2.json()["items"])


def test_dashboard_and_community_objects_are_typed_in_openapi(client):
    """The frontend reads these without casts, so their shape is part of the contract."""
    spec = client.get("/openapi.json").json()["components"]["schemas"]
    dash = spec["DashboardResponse"]["properties"]
    for k, model in (("network", "DashboardNetwork"), ("communities", "DashboardCommunities"),
                     ("analytics", "DashboardAnalytics")):
        assert dash[k]["$ref"].endswith(model)
    assert spec["CommunitiesResponse"]["properties"]["distribution"]["$ref"].endswith("CommunityDistribution")
    d = client.get("/api/v1/dashboard/summary").json()
    assert d["network"]["weakly_connected_components"]["largest"] <= d["network"]["num_nodes"]
    assert sum(d["communities"]["distribution"]["histogram"].values()) == d["communities"]["count"]


# ── rankings cost and influence-score filters (frontend redesign) ──────────
def test_cost_and_score_filters_apply_before_paging(client, app_state):
    G = app_state.bundle.graph
    out = client.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "min_cost": 2000,
                                                          "max_cost": 6000, "page_size": 200}).json()
    assert out["total"] > 0 and out["filters"]["min_cost"] == 2000 and out["filters"]["max_cost"] == 6000
    for it in out["items"]:
        assert 2000 <= it["cost_quote"] <= 6000
        assert it["cost_quote"] == G.nodes[it["influencer_id"]]["cost_quote"]
    assert [i["position"] for i in out["items"]] == list(range(1, len(out["items"]) + 1))
    full = client.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "page_size": 200}).json()
    assert out["total"] < full["total"]


def test_min_influence_score_filter(client):
    out = client.get("/api/v1/analytics/rankings", params={"rank_by": "pagerank", "min_influence_score": 0.3,
                                                          "page_size": 200}).json()
    assert out["total"] > 0 and all(i["influence_score"] >= 0.3 for i in out["items"])
    bad = client.get("/api/v1/analytics/rankings", params={"min_cost": 9000, "max_cost": 100})
    assert bad.status_code == 422
    assert client.get("/api/v1/analytics/rankings", params={"min_influence_score": 2}).status_code == 422


def test_degree_stats_and_methodology_are_typed(client):
    spec = client.get("/openapi.json").json()["components"]["schemas"]
    assert spec["GraphStatsResponse"]["properties"]["in_degree"]["$ref"].endswith("DegreeStats")
    for k, m in (("pagerank", "PagerankMethod"), ("betweenness", "BetweennessInfo"), ("closeness", "ClosenessMethod"), ("louvain", "LouvainMethod")):
        assert spec["AnalyticsSummaryResponse"]["properties"][k]["$ref"].endswith(m)
    g = client.get("/api/v1/graph/stats").json()
    assert sum(g["in_degree"]["histogram"].values()) == g["num_nodes"]
    a = client.get("/api/v1/analytics/summary").json()
    assert a["louvain"]["communities"] > 0 and a["pagerank"]["alpha"] == 0.85
