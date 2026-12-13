"""Dashboard, analytics and topology endpoints all serve the single AnalyticsStore."""


def test_dashboard_summary(client, app_state):
    d = client.get("/api/v1/dashboard/summary", params={"top": 5}).json()
    assert len(d["top_influencers"]) == 5 and len(d["top_communities"]) <= 5
    assert d["communities"]["modularity"] == round(app_state.analytics.modularity, 6)
    assert {o["key"] for o in d["optimizers"]} == {"blii", "greedy", "celf", "celf_pp", "community",
                                                    "prefilter_celf", "growth_recency"}
    assert client.get("/api/v1/dashboard/summary", params={"top": 0}).status_code == 422


def test_node_object_contract(client):
    d = client.get("/api/v1/analytics/nodes/user_1").json()
    for k in ("influencer_id", "name", "degree_metrics", "pagerank", "betweenness", "closeness",
              "weighted_strength", "community_id", "influence_score", "rank", "dataset_version", "config_hash"):
        assert k in d
    assert d["influence_score"]["type"].startswith("heuristic")
    assert client.get("/api/v1/analytics/nodes/nope").status_code == 404


def test_summary_metadata(client):
    m = client.get("/api/v1/analytics/summary").json()
    assert m["pagerank"]["graph"].startswith("reversed") and m["louvain"]["modularity"] > 0 and m["nodes"] == 4500


def test_rankings_endpoint(client):
    r = client.get("/api/v1/analytics/rankings", params={"rank_by": "weighted_degree", "page_size": 10,
                                                          "niche": "payments"}).json()
    vals = [x["value"] for x in r["items"]]
    assert vals == sorted(vals, reverse=True) and r["total"] > 0
    assert all("payments" in x["niche"].lower() and x["account_active"] for x in r["items"])
    custom = client.get("/api/v1/analytics/rankings",
                        params={"score_weights": "pagerank:0.4,closeness:0.3,out_strength:0.3"}).json()
    assert custom["score_weights"] == {"pagerank": 0.4, "closeness": 0.3, "out_strength": 0.3}
    for bad in ({"score_weights": "pagerank:0.9"}, {"page_size": 1000}, {"rank_by": "followers"},
                {"niche": "tiktok"}, {"community_id": 99999}, {"order": "up"}):
        assert client.get("/api/v1/analytics/rankings", params=bad).status_code == 422


def test_communities(client):
    d = client.get("/api/v1/analytics/communities", params={"page_size": 3}).json()
    assert d["count"] >= len(d["items"]) and d["modularity"] > 0
    assert client.get("/api/v1/analytics/communities/0").json()["community_id"] == 0
    assert client.get("/api/v1/analytics/communities/99999").status_code == 404


def test_topology_real_edges(client, app_state):
    G = app_state.bundle.graph
    for path in ("/api/v1/graph/sample?max_nodes=60", "/api/v1/graph/ego/user_1?radius=2",
                 "/api/v1/graph/community/0?max_nodes=50"):
        d = client.get(path).json()
        assert d["edges"]
        ids = {n["influencer_id"] for n in d["nodes"]}
        for e in d["edges"]:
            assert G.has_edge(e["source"], e["target"]) and e["source"] in ids and e["target"] in ids
        for n in d["nodes"]:
            assert n["cost_quote"] == G.nodes[n["influencer_id"]]["cost_quote"]
            assert "id" not in n and "cost" not in n and "influence" not in n  # canonical names only
    assert client.get("/api/v1/graph/sample", params={"max_nodes": 401}).status_code == 422
    assert client.get("/api/v1/graph/ego/nope").status_code == 404
    assert client.get("/api/v1/graph/community/99999").status_code == 404


def test_neighbors_and_edges(client, app_state):
    G = app_state.bundle.graph
    nb = client.get("/api/v1/graph/neighbors/user_1", params={"direction": "out"}).json()
    assert nb["incoming"] is None and nb["outgoing"]["total"] == G.out_degree("user_1")
    u, v = next(iter(G.edges()))
    e = client.get(f"/api/v1/graph/edges/{u}/{v}").json()
    assert e["edge"]["source"] == u and e["edge"]["influence_probability"] == G.edges[u, v]["influence_probability"]
    assert (e["reverse_edge"] is not None) == G.has_edge(v, u)
    missing = next(w for w in G.nodes() if not G.has_edge(u, w) and w != u)
    assert client.get(f"/api/v1/graph/edges/{u}/{missing}").status_code == 404


def test_one_partition_everywhere(client, app_state):
    assert app_state.opt.partition is app_state.analytics.partition
    roster = client.post("/api/v1/optimize/community", json={"budget": 30000}).json()["selected_influencers"]
    for row in roster:
        assert row["community_id"] == app_state.analytics.partition[row["influencer_id"]]
