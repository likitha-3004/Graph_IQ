"""
Phase 9 — regression against the original audit baseline (backend/data/legacy/main_v1.py).

LEGACY_ROUTES is every route the original app served. LEGACY_FIELDS is every
response field the original dashboard read. Each one must either still exist
or be listed in MIGRATED with the field that replaced it, and every legacy
route must appear in the route-audit table in docs/API.md. A feature can
therefore only disappear deliberately and documented, never silently.
"""
import os

import pytest

from graphiq_data import load_validated_graph

LEGACY_ROUTES = [
    ("POST", "/api/auth/login"), ("POST", "/api/auth/register"), ("POST", "/api/auth/signup"),
    ("GET", "/api/auth/me"), ("GET", "/health"), ("GET", "/api/v1/niches"), ("GET", "/api/v1/graph/sample"),
    ("GET", "/api/v1/graph/ego/{node_id}"), ("POST", "/api/v1/optimize"), ("POST", "/api/v1/optimize/celf"),
    ("POST", "/api/v1/optimize/graphsage-celf"), ("POST", "/api/v1/optimize/community"),
    ("POST", "/api/v1/optimize/temporal-gnn"), ("POST", "/api/v1/optimize/compare"),
    ("POST", "/api/v1/nlp/score-relevance"), ("POST", "/api/v1/evaluate/monte-carlo"),
]

# legacy optimizer response field -> current field (None = kept under the same name)
LEGACY_OPT_FIELDS = {
    "algorithm": None, "remaining_budget": None, "selected_influencers": None,
    "budget_allocated": "budget", "total_spent": "total_cost", "seeds_selected_count": "seed_count",
    "optimized_seed_roster": "selected_influencers", "audit_trail": "selected_influencers",
    "seeds": "seed_ids",
    # was a follower sum mislabelled as reach; kept, honestly named, as context only
    "total_estimated_audience_reach": "seed_followers_total", "total_reach": "seed_followers_total",
    # was a heuristic score; replaced by the IC expected spread every optimizer now reports
    "estimated_spread": "expected_ic_spread", "expected_influence": "expected_ic_spread",
}
LEGACY_MC_FIELDS = {
    "seed_ids": None, "standard_deviation": None, "min_spread": None, "max_spread": None,
    "mean_influence_spread": "expected_spread", "num_simulations": "simulation_count",
    "seeds_evaluated": "seed_ids",
}
LEGACY_TOKEN_FIELDS = {"access_token": None, "token_type": None, "username": None, "expires_in_minutes": None}
# legacy /health fields moved to /ready and /api/v1/graph/stats in Phase 5 (documented in docs/API.md)
LEGACY_HEALTH_MOVED = {"redis_connected": ("/ready", "redis"), "pagerank_computed": ("/ready", "graph_loaded"),
                       "version": ("/health", "version"), "status": ("/health", "status")}


def _seeds(client):
    r = client.post("/api/v1/optimize", json={"budget": 20000})
    return r.json()["seed_ids"]


def test_every_legacy_route_is_still_served(client):
    served = {(m, r.path) for r in client.app.routes if hasattr(r, "methods") for m in r.methods}
    missing = [rt for rt in LEGACY_ROUTES if rt not in served]
    assert not missing, f"legacy routes lost: {missing}"


# how each legacy route is named in the docs/API.md route-audit table
AUDIT_NAMES = {
    "/api/auth/login": "/api/auth/login", "/api/auth/register": "/register", "/api/auth/signup": "/signup",
    "/api/auth/me": "/me", "/health": "/health", "/api/v1/niches": "/api/v1/niches",
    "/api/v1/graph/sample": "/api/v1/graph/sample", "/api/v1/graph/ego/{node_id}": "/api/v1/graph/ego/",
    "/api/v1/optimize": "/api/v1/optimize*", "/api/v1/optimize/celf": "/api/v1/optimize*",
    "/api/v1/optimize/community": "/api/v1/optimize*", "/api/v1/optimize/graphsage-celf": "/graphsage-celf",
    "/api/v1/optimize/temporal-gnn": "/temporal-gnn", "/api/v1/optimize/compare": "/api/v1/optimize/compare",
    "/api/v1/nlp/score-relevance": "/api/v1/nlp/score-relevance",
    "/api/v1/evaluate/monte-carlo": "/api/v1/evaluate/monte-carlo",
}


def test_every_legacy_route_is_documented_in_the_route_audit(backend_dir):
    with open(os.path.join(backend_dir, "docs", "API.md")) as f:
        audit = f.read().split("## Route audit", 1)[1]
    assert set(AUDIT_NAMES) == {p for _, p in LEGACY_ROUTES}
    for path, name in AUDIT_NAMES.items():
        assert name in audit, f"{path} ({name}) not in docs/API.md route audit"


def test_legacy_optimizer_fields_present_or_mapped(client):
    body = client.post("/api/v1/optimize", json={"budget": 50000, "niche_filter": None}).json()
    for old, new in LEGACY_OPT_FIELDS.items():
        assert (new or old) in body, (old, new)


def test_legacy_monte_carlo_fields_present_or_mapped(client):
    body = client.post("/api/v1/evaluate/monte-carlo", json={"seed_ids": _seeds(client)[:3]}).json()
    for old, new in LEGACY_MC_FIELDS.items():
        assert (new or old) in body, (old, new)


def test_legacy_auth_flow_and_token_shape(client):
    from fastapi.testclient import TestClient
    c = TestClient(client.app)
    r = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"})   # same form login
    assert r.status_code == 200
    for old, new in LEGACY_TOKEN_FIELDS.items():
        assert (new or old) in r.json()
    me = c.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["username"] == "admin"


def test_legacy_health_fields_moved_not_lost(client):
    for old, (route, field) in LEGACY_HEALTH_MOVED.items():
        assert field in client.get(route).json(), (old, route, field)


def test_blii_still_works_and_respects_budget(client, app_state):
    G = app_state.bundle.graph
    for budget in (5000, 50000):
        r = client.post("/api/v1/optimize", json={"budget": budget})
        assert r.status_code == 200
        b = r.json()
        assert b["algorithm"] == "blii" and b["seed_count"] > 0
        assert sum(float(G.nodes[s]["cost_quote"]) for s in b["seed_ids"]) <= budget + 1e-6
        assert b["expected_ic_spread"] >= b["seed_count"]


def test_legacy_request_shapes_still_accepted(client):
    # the original dashboard sent {budget, niche_filter} and the "All Categories" sentinel
    assert client.post("/api/v1/optimize/celf", json={"budget": 30000, "niche_filter": "All Categories"}).status_code == 200
    assert client.post("/api/v1/optimize/community", json={"budget": 30000}).status_code == 200
    assert client.post("/api/v1/optimize/compare", json={"budget": 20000}).status_code == 200
    # renamed heuristics still answer on their old paths, saying so
    # deprecated_path carries the replacement route the client should move to
    spec = client.get("/openapi.json").json()["paths"]
    for old, new, key in (("/api/v1/optimize/graphsage-celf", "/api/v1/optimize/prefilter-celf", "prefilter_celf"),
                          ("/api/v1/optimize/temporal-gnn", "/api/v1/optimize/growth-recency", "growth_recency")):
        b = client.post(old, json={"budget": 20000}).json()
        assert b["algorithm"] == key and b["deprecated_path"] == new
        assert spec[old]["post"].get("deprecated") is True


def test_compare_covers_more_than_the_original_four(client):
    keys = set(client.post("/api/v1/optimize/compare", json={"budget": 20000}).json()["results"])
    assert {"blii", "celf", "community"} <= keys and len(keys) == 7


def test_csv_loading_works_and_legacy_schema_is_refused_clearly(backend_dir, tmp_path):
    b = load_validated_graph(backend_dir, strict=True)
    assert b.graph.number_of_nodes() == 4500 and b.validation.ok and b.validation.status == "passed" and b.fingerprint_verified
    # the schema-1 CSVs are kept for reference; loading them must fail loudly, not half-work
    legacy = os.path.join(backend_dir, "data", "legacy")
    if not os.path.exists(os.path.join(legacy, "b2b_nodes_v1.csv")):
        pytest.skip("legacy CSVs not present")
    import shutil
    shutil.copy(os.path.join(legacy, "b2b_nodes_v1.csv"), tmp_path / "b2b_nodes.csv")
    shutil.copy(os.path.join(legacy, "b2b_edges_v1.csv"), tmp_path / "b2b_edges.csv")
    with pytest.raises(Exception) as exc:
        load_validated_graph(str(tmp_path), strict=True)
    assert str(exc.value)
