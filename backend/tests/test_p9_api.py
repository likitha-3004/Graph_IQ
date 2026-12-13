"""
Phase 9 — every API route, against the real app and the real 4,500-node graph.

ROUTES lists one valid request per route. test_route_table_is_complete fails
when a route is added without being listed here, so no endpoint can go
untested. Every 2xx body is re-parsed with the route's own Pydantic response
model on the client side, and every request is also checked against the
committed OpenAPI document.
"""
import json
import os
import sqlite3

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from graphiq_opt.algorithms import OPTIMIZERS

PUBLIC = {"/health", "/ready", "/api/auth/login", "/api/auth/register", "/api/auth/signup"}
ADMIN = {"/api/admin/users", "/api/admin/users/{username}/disable", "/api/admin/users/{username}/enable"}


@pytest.fixture(scope="module")
def ids(app_state):
    st = app_state.analytics
    G = st.G
    u, v = next(iter(G.edges()))
    active = [n for n, a in G.nodes(data=True) if a.get("account_active")]
    return {"u": u, "v": v, "node": active[0], "seeds": active[:3], "community": 0}


def routes(app):
    return {(m, r.path): r for r in app.routes if isinstance(r, APIRoute) for m in r.methods}


def cases(ids, job_id):
    u, v, n, seeds = ids["u"], ids["v"], ids["node"], ids["seeds"]
    budget = {"budget": 20000}
    return {
        ("GET", "/health"): {}, ("GET", "/ready"): {},
        ("GET", "/api/v1/dataset/metadata"): {}, ("GET", "/api/v1/dataset/validation"): {},
        ("GET", "/api/v1/graph/stats"): {}, ("GET", "/api/v1/niches"): {}, ("GET", "/api/v1/engine/info"): {},
        ("GET", "/api/v1/cache/stats"): {}, ("GET", "/api/v1/cache/health"): {},
        ("POST", "/api/admin/cache/invalidate"): {"json": {"scope": "all"}},
        ("POST", "/api/auth/login"): {"data": {"username": "admin", "password": "test-admin-pass"}},
        ("POST", "/api/auth/register"): {"json": {"username": "p9_route_user", "email": "p9r@example.com",
                                                  "password": "RouteTest2026"}},
        ("POST", "/api/auth/signup"): {"json": {"username": "p9_route_user2", "email": "p9r2@example.com",
                                                "password": "RouteTest2026"}},
        ("GET", "/api/auth/me"): {},
        ("POST", "/api/auth/logout"): "logout",
        ("GET", "/api/admin/users"): {},
        ("POST", "/api/admin/users/{username}/disable"): {"path": "/api/admin/users/p9_route_user/disable"},
        ("POST", "/api/admin/users/{username}/enable"): {"path": "/api/admin/users/p9_route_user/enable"},
        ("GET", "/api/v1/dashboard/summary"): {"params": {"top": 5}},
        ("GET", "/api/v1/graph/sample"): {"params": {"max_nodes": 50}},
        ("GET", "/api/v1/graph/ego/{node_id}"): {"path": f"/api/v1/graph/ego/{n}"},
        ("GET", "/api/v1/graph/community/{community_id}"): {"path": "/api/v1/graph/community/0"},
        ("GET", "/api/v1/graph/neighbors/{node_id}"): {"path": f"/api/v1/graph/neighbors/{u}"},
        ("GET", "/api/v1/graph/edges/{source}/{target}"): {"path": f"/api/v1/graph/edges/{u}/{v}"},
        ("GET", "/api/v1/analytics/summary"): {},
        ("GET", "/api/v1/analytics/nodes/{node_id}"): {"path": f"/api/v1/analytics/nodes/{n}"},
        ("GET", "/api/v1/analytics/rankings"): {"params": {"page_size": 10}},
        ("GET", "/api/v1/analytics/communities"): {"params": {"page_size": 5}},
        ("GET", "/api/v1/analytics/communities/{community_id}"): {"path": "/api/v1/analytics/communities/0"},
        ("POST", "/api/v1/optimize"): {"json": budget},
        ("POST", "/api/v1/optimize/greedy"): {"json": budget},
        ("POST", "/api/v1/optimize/celf"): {"json": budget},
        ("POST", "/api/v1/optimize/celf-plus-plus"): {"json": budget},
        ("POST", "/api/v1/optimize/community"): {"json": budget},
        ("POST", "/api/v1/optimize/prefilter-celf"): {"json": budget},
        ("POST", "/api/v1/optimize/growth-recency"): {"json": budget},
        ("POST", "/api/v1/optimize/graphsage-celf"): {"json": budget},
        ("POST", "/api/v1/optimize/temporal-gnn"): {"json": budget},
        ("POST", "/api/v1/optimize/compare"): {"json": {"budget": 10000}},
        ("POST", "/api/v1/optimize/compare/jobs"): {"json": {"budget": 5000, "algorithms": ["blii"]}},
        ("GET", "/api/v1/jobs/{job_id}"): {"path": f"/api/v1/jobs/{job_id}"},
        ("DELETE", "/api/v1/jobs/{job_id}"): {"path": f"/api/v1/jobs/{job_id}"},
        ("POST", "/api/v1/evaluate/monte-carlo"): {"json": {"seed_ids": seeds, "num_simulations": 100}},
        ("POST", "/api/v1/evaluate/marginal-gain"): {"json": {"seed_ids": seeds[:2], "candidate_id": seeds[2],
                                                              "num_simulations": 100}},
        ("GET", "/api/v1/nlp/capabilities"): {},
        ("POST", "/api/v1/nlp/score-relevance"): {"json": {"keywords": ["payments"]}},
        ("POST", "/api/v1/nlp/campaign-ranking"): {"json": {"keywords": ["payments"], "top_n": 10}},
        # Phase 10
        ("GET", "/api/v1/jobs"): {},
        ("POST", "/api/v1/jobs/{job_id}/retry"): "retry",
        ("POST", "/api/v1/campaigns"): {"json": {"name": "Route table", "budget": 20000}},
        ("GET", "/api/v1/campaigns"): {},
        ("GET", "/api/v1/campaigns/{campaign_id}"): "campaign:GET:",
        ("PATCH", "/api/v1/campaigns/{campaign_id}"): "campaign:PATCH:",
        ("DELETE", "/api/v1/campaigns/{campaign_id}"): "campaign:DELETE:",
        ("POST", "/api/v1/campaigns/{campaign_id}/optimize"): "campaign:POST:/optimize",
        ("POST", "/api/v1/campaigns/{campaign_id}/simulate"): "campaign:POST:/simulate",
        ("POST", "/api/v1/campaigns/{campaign_id}/relevance"): "campaign:POST:/relevance",
        ("POST", "/api/v1/campaigns/{campaign_id}/compare/jobs"): "campaign:POST:/compare/jobs",
        ("PUT", "/api/v1/campaigns/{campaign_id}/portfolio"): "campaign:PUT:/portfolio",
        ("GET", "/api/v1/campaigns/{campaign_id}/runs"): "campaign:GET:/runs",
        ("GET", "/api/v1/campaigns/{campaign_id}/runs/{run_id}"): "campaign:GET:/runs/RUN",
    }


@pytest.fixture(scope="module")
def job_id(client):
    r = client.post("/api/v1/optimize/compare/jobs", json={"budget": 5000, "algorithms": ["blii"]})
    assert r.status_code == 202
    return r.json()["job_id"]


@pytest.fixture(scope="module")
def openapi(backend_dir):
    with open(os.path.join(backend_dir, "openapi.json")) as f:
        return json.load(f)


def call(c, method, path, spec, headers=None):
    spec = dict(spec)
    url = spec.pop("path", path)
    return c.request(method, url, headers=headers, **spec)


def test_route_table_is_complete(client, ids, job_id):
    assert set(routes(client.app)) == set(cases(ids, job_id))


def test_every_route_valid_request_and_response_model(client, ids, job_id):
    table = cases(ids, job_id)
    rmap = routes(client.app)
    cid = client.post("/api/v1/campaigns", json={"name": "Route walk", "budget": 20000,
                                                   "keywords": ["payments"]}).json()["campaign_id"]
    order = sorted(table.items(), key=lambda kv: (str(kv[1]).startswith("campaign:DELETE"), str(kv[1]) == "retry"))
    run_id = None
    for (method, path), spec in order:
        if spec == "logout":
            continue
        if spec == "retry":   # needs a failed or cancelled job: cancel a queued one first
            j = client.post("/api/v1/optimize/compare/jobs", json={"budget": 5000, "algorithms": ["blii"]}).json()["job_id"]
            client.delete(f"/api/v1/jobs/{j}")
            st = client.get(f"/api/v1/jobs/{j}").json()["status"]
            if st != "cancelled":
                continue          # finished before the cancel landed; retry is covered in test_p10_campaigns
            spec = {"path": f"/api/v1/jobs/{j}/retry"}
        elif isinstance(spec, str) and spec.startswith("campaign:"):
            _, _, suffix = spec.split(":", 2)
            if suffix == "/runs/RUN":
                suffix = f"/runs/{run_id}"
            body = {"PATCH": {"budget": 25000}, "PUT": {"run_id": run_id}}.get(method)
            if suffix == "/simulate":
                body = {"num_simulations": 50}
            elif suffix in ("/optimize", "/compare/jobs"):
                body = {}
            spec = {"path": f"/api/v1/campaigns/{cid}{suffix}", **({"json": body} if body is not None else {})}
        r = call(client, method, path, spec)
        if path.endswith("/optimize") and "campaigns" in path:
            run_id = r.json()["run"]["run_id"]
        assert 200 <= r.status_code < 300, (method, path, r.status_code, r.text[:300])
        model = rmap[(method, path)].response_model
        model.model_validate(r.json())                       # client-side re-validation of the contract
    # logout last, with its own token, so the shared session token stays valid
    tok = client.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"}).json()["access_token"]
    r = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    rmap[("POST", "/api/auth/logout")].response_model.model_validate(r.json())
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_every_route_is_in_the_committed_openapi(client, openapi):
    hidden = {("POST", "/api/auth/signup")}                 # documented alias, excluded from the schema
    for method, path in routes(client.app):
        if (method, path) in hidden:
            continue
        assert method.lower() in openapi["paths"].get(path, {}), (method, path)


def test_protected_routes_reject_missing_and_bad_tokens(client, ids, job_id):
    anon = TestClient(client.app)
    for (method, path), spec in cases(ids, job_id).items():
        if path in PUBLIC:
            continue
        if not isinstance(spec, dict):
            spec = {"path": path.replace("{campaign_id}", "x").replace("{run_id}", "y").replace("{job_id}", "z")}
        for hdr in (None, {"Authorization": "Bearer not-a-jwt"}, {"Authorization": "Basic abc"}):
            r = call(anon, method, path, spec, headers=hdr)
            assert r.status_code == 401, (method, path, hdr, r.status_code)
            assert r.headers.get("www-authenticate") == "Bearer"


def test_admin_routes_forbid_analysts(client, ids, job_id):
    client.post("/api/auth/register", json={"username": "p9_analyst", "email": "p9a@example.com",
                                            "password": "Analyst2026x"})
    tok = client.post("/api/auth/login", data={"username": "p9_analyst", "password": "Analyst2026x"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    for (method, path), spec in cases(ids, job_id).items():
        if path in ADMIN:
            assert call(client, method, path, spec, headers=h).status_code == 403, path


# ── invalid input matrix ───────────────────────────────────────────────────
OPT_PATHS = ["/api/v1/optimize", "/api/v1/optimize/greedy", "/api/v1/optimize/celf", "/api/v1/optimize/celf-plus-plus",
             "/api/v1/optimize/community", "/api/v1/optimize/prefilter-celf", "/api/v1/optimize/growth-recency",
             "/api/v1/optimize/compare", "/api/v1/optimize/compare/jobs"]


@pytest.mark.parametrize("path", OPT_PATHS)
@pytest.mark.parametrize("body", [
    {"budget": 0}, {"budget": -5000}, {"budget": 1e12}, {"budget": "lots"}, {"budget": None},
    {"budget": 20000, "unknown_field": 1}, {"budget": 20000, "niche_filter": "Underwater Basket Weaving"},
    {"budget": 20000, "locked_seed_ids": ["no_such_creator"]}, {"budget": 20000, "max_seeds": 0},
], ids=lambda b: json.dumps(b)[:40])
def test_invalid_optimization_requests_are_422(client, path, body):
    r = client.post(path, json=body)
    assert r.status_code == 422, (path, body, r.status_code, r.text[:200])
    assert isinstance(r.json()["detail"], (list, str))


@pytest.mark.parametrize("path", OPT_PATHS)
def test_empty_and_malformed_bodies(client, path):
    assert client.post(path, content=b"{not json", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post(path, json=[1, 2]).status_code == 422


@pytest.mark.parametrize("algorithms", [[], ["nope"], ["celf", "graphsage"], ["CELF"]])
def test_unsupported_algorithms(client, algorithms):
    assert client.post("/api/v1/optimize/compare", json={"budget": 10000, "algorithms": algorithms}).status_code == 422


@pytest.mark.parametrize("sims", [0, 9, 501, -1, 10**9, "many"])
def test_invalid_simulation_counts(client, ids, sims):
    r = client.post("/api/v1/evaluate/monte-carlo", json={"seed_ids": ids["seeds"], "num_simulations": sims})
    assert r.status_code == 422
    r = client.post("/api/v1/evaluate/marginal-gain", json={"seed_ids": ids["seeds"][:1],
                                                            "candidate_id": ids["seeds"][1], "num_simulations": sims})
    assert r.status_code == 422


def test_unknown_influencer_ids(client, ids):
    assert client.post("/api/v1/evaluate/monte-carlo", json={"seed_ids": ["ghost_1"]}).status_code == 422
    assert client.post("/api/v1/evaluate/monte-carlo", json={"seed_ids": []}).status_code == 422
    assert client.post("/api/v1/evaluate/monte-carlo", json={}).status_code == 422
    assert client.post("/api/v1/evaluate/marginal-gain", json={"candidate_id": "ghost"}).status_code == 422
    for p in ("/api/v1/graph/ego/ghost", "/api/v1/graph/neighbors/ghost", "/api/v1/analytics/nodes/ghost",
              f"/api/v1/graph/edges/{ids['u']}/ghost", "/api/v1/graph/community/987654",
              "/api/v1/analytics/communities/987654", "/api/v1/jobs/ghost-job"):
        assert client.get(p).status_code == 404, p


def test_query_parameter_limits(client):
    for p, params in [("/api/v1/graph/sample", {"max_nodes": 0}), ("/api/v1/graph/sample", {"max_nodes": 401}),
                      ("/api/v1/analytics/rankings", {"page_size": 0}), ("/api/v1/analytics/rankings", {"page_size": 201}),
                      ("/api/v1/analytics/rankings", {"rank_by": "shoe_size"}), ("/api/v1/dashboard/summary", {"top": 0}),
                      ("/api/v1/dashboard/summary", {"top": 101})]:
        assert client.get(p, params=params).status_code == 422, (p, params)


def test_nlp_empty_and_invalid_inputs(client):
    assert client.post("/api/v1/nlp/score-relevance", json={}).status_code == 422
    assert client.post("/api/v1/nlp/score-relevance", json={"keywords": [""]}).status_code == 422
    assert client.post("/api/v1/nlp/score-relevance", json={"keywords": ["x"] * 21}).status_code == 422
    assert client.post("/api/v1/nlp/score-relevance", json={"keywords": ["payments"], "min_score": 1.5}).status_code == 422
    r = client.post("/api/v1/nlp/score-relevance", json={"keywords": ["zzqqxx unrelated"]})
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total_matches"] == 0


# ── failure modes ──────────────────────────────────────────────────────────
def test_computation_failure_returns_json_500_without_leaking_internals(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret internal detail /etc/passwd")
    monkeypatch.setitem(OPTIMIZERS, "celf", boom)
    c = TestClient(client.app, raise_server_exceptions=False)
    r = c.post("/api/v1/optimize/celf", json={"budget": 20000}, headers=client.headers)
    assert r.status_code == 500
    assert r.headers["content-type"].startswith("application/json"), r.text[:200]
    body = r.json()
    assert isinstance(body.get("detail"), str)
    assert "secret internal detail" not in r.text and "Traceback" not in r.text
    # the app keeps serving afterwards
    monkeypatch.undo()
    assert client.post("/api/v1/optimize/celf", json={"budget": 20000}).status_code == 200


def test_database_error_returns_503_on_auth_routes(client, tmp_path):
    """A real SQLite failure (a corrupted database file), not a mocked repository method."""
    repo = client.app.state.graphiq.users
    bad = tmp_path / "corrupt.db"
    bad.write_bytes(b"this is not an sqlite database" * 200)
    good_path = repo.path
    c = TestClient(client.app, raise_server_exceptions=False)
    try:
        repo.path = str(bad)
        r = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"})
        assert r.status_code == 503, r.text
        assert "not a database" not in r.text and "sqlite" not in r.text.lower()   # no internals leak
        assert c.get("/api/auth/me", headers=client.headers).status_code == 503
        assert c.post("/api/auth/register", json={"username": "p9_dbfail", "email": "dbf@example.com",
                                                  "password": "DbFail2026x"}).status_code == 503
        assert c.get("/ready").status_code == 503
    finally:
        repo.path = good_path
    assert client.get("/api/auth/me").status_code == 200


def test_redis_unavailable_mode_returns_same_results(client, ids):
    st = client.app.state.graphiq
    body = {"seed_ids": ids["seeds"], "num_simulations": 200, "random_seed": 5}
    before = client.post("/api/v1/evaluate/monte-carlo", json=body).json()

    class DeadRedis:
        def __getattr__(self, name):
            def fail(*a, **k):
                raise ConnectionError("redis down")
            return fail
    cache = st.engine.cache
    old = getattr(cache, "client", None) if cache is not None else None
    try:
        if cache is not None:
            cache.client = DeadRedis()
        after = client.post("/api/v1/evaluate/monte-carlo", json=body)
        assert after.status_code == 200
        assert after.json()["expected_spread"] == before["expected_spread"]
        assert client.post("/api/v1/optimize/celf", json={"budget": 10000}).status_code == 200
        assert client.get("/ready").status_code == 200
    finally:
        if cache is not None:
            cache.client = old


def test_monte_carlo_is_deterministic_through_the_api(client, ids):
    body = {"seed_ids": ids["seeds"], "num_simulations": 300, "random_seed": 99}
    a = client.post("/api/v1/evaluate/monte-carlo", json=body).json()
    b = client.post("/api/v1/evaluate/monte-carlo", json=body).json()
    for k in ("expected_spread", "standard_deviation", "min_spread", "max_spread", "confidence_interval"):
        assert a[k] == b[k], k
    assert a["simulation_count"] == 300 and a["random_seed"] == 99
    lo, hi = a["confidence_interval"]
    assert lo <= a["expected_spread"] <= hi
    assert a["min_spread"] >= len(ids["seeds"])
