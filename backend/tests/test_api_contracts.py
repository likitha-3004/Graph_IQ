"""Failure modes, persistence, auth lifecycle and schema guarantees."""
import math
import sqlite3

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from conftest import make_settings


def _login(c, user="admin", pw="test-admin-pass"):
    return c.post("/api/auth/login", data={"username": user, "password": pw})


# ---------------------------------------------------------------- schema
def test_every_route_declares_a_response_model(client):
    missing = [r.path for r in client.app.routes if isinstance(r, APIRoute) and r.response_model is None]
    assert not missing, missing


def test_openapi_has_no_untyped_responses(client):
    spec = client.get("/openapi.json").json()
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            ok = [c for c in op["responses"] if c.startswith("2")]
            assert ok, (path, method)
            content = op["responses"][ok[0]].get("content", {}).get("application/json", {})
            assert content.get("schema"), (path, method)


def test_safe_json_replaces_non_finite():
    from utils.json_safety import SafeJSONResponse, finite
    assert finite({"a": [math.nan, math.inf, 1.0]}) == {"a": [None, None, 1.0]}
    body = SafeJSONResponse({"x": math.nan}).body
    assert body == b'{"x":null}'


def test_validation_errors_use_422_with_detail(client):
    r = client.post("/api/v1/optimize/celf", json={"budget": -1})
    assert r.status_code == 422 and isinstance(r.json()["detail"], list)


# ---------------------------------------------------------------- auth
def test_register_login_me_logout(tmp_path, backend_dir):
    with TestClient(__import__("main").create_app(make_settings(tmp_path, data_dir=str(tmp_path / "none")))) as c:
        r = c.post("/api/auth/register", json={"username": "alice", "password": "s3cret-pass", "email": "a@x.io"})
        assert r.status_code == 201 and r.json()["username"] == "alice"
        assert c.post("/api/auth/register", json={"username": "bob", "password": "s3cret-pass",
                                                 "email": "A@X.io"}).status_code == 409  # email unique, case-insens.
        assert c.post("/api/auth/register", json={"username": "ALICE", "password": "s3cret-pass", "email": "alice2@x.io"}).status_code == 409
        assert c.post("/api/auth/register", json={"username": "c", "password": "s3cret-pass", "email": "c@x.io"}).status_code == 422
        assert c.post("/api/auth/register", json={"username": "carol", "password": "short", "email": "carol@x.io"}).status_code == 422
        assert _login(c, "alice", "wrong-pass").status_code == 401
        tok = _login(c, "alice", "s3cret-pass").json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        me = c.get("/api/auth/me", headers=h).json()
        assert me["username"] == "alice" and me["role"] == "user"
        assert c.post("/api/auth/logout", headers=h).status_code == 200
        assert c.get("/api/auth/me", headers=h).status_code == 401  # revoked
        con = sqlite3.connect(str(tmp_path / "graphiq.db"))
        pw = con.execute("select password_hash from users where username='alice'").fetchone()[0]
        assert pw.startswith("$2") and "s3cret" not in pw


def test_persistence_across_instances_shares_one_db(tmp_path):
    from main import create_app
    s = make_settings(tmp_path, data_dir=str(tmp_path / "none"))
    with TestClient(create_app(s)) as a, TestClient(create_app(s)) as b:  # two "workers"
        assert a.post("/api/auth/register", json={"username": "dora", "password": "s3cret-pass", "email": "dora@x.io"}).status_code == 201
        tok = _login(b, "dora", "s3cret-pass").json()["access_token"]
        assert a.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
        assert b.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    with TestClient(create_app(s)) as c:  # restart
        assert _login(c, "dora", "s3cret-pass").status_code == 200


def test_token_signed_with_other_key_rejected(tmp_path):
    from jose import jwt
    from main import create_app
    with TestClient(create_app(make_settings(tmp_path, data_dir=str(tmp_path / "none")))) as c:
        forged = jwt.encode({"sub": "admin", "jti": "x", "exp": 9999999999}, "other-key", algorithm="HS256")
        assert c.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_legacy_users_json_migrated_once(tmp_path):
    import json
    from main import create_app
    from services.auth_service import hash_password
    legacy = tmp_path / "users.json"
    legacy.write_text(json.dumps({"eve": hash_password("legacy-pass")}))
    s = make_settings(tmp_path, data_dir=str(tmp_path / "none"), legacy_users_file=str(legacy))
    with TestClient(create_app(s)) as c:
        assert _login(c, "eve", "legacy-pass").status_code == 200
    legacy.write_text(json.dumps({"mallory": hash_password("x-pass-123")}))
    with TestClient(create_app(s)) as c:
        assert _login(c, "mallory", "x-pass-123").status_code == 401  # migration runs once


# ---------------------------------------------------------------- missing graph
def test_missing_graph_degrades_cleanly(tmp_path):
    from main import create_app
    with TestClient(create_app(make_settings(tmp_path, data_dir=str(tmp_path / "empty")))) as c:
        h = c.get("/health").json()
        assert h["status"] == "ok" and h["graph_loaded"] is False
        r = c.get("/ready")
        assert r.status_code == 503 and r.json()["ready"] is False and r.json()["graph_error"]
        hdr = {"Authorization": f"Bearer {_login(c).json()['access_token']}"}
        for method, path, body in (("get", "/api/v1/graph/stats", None), ("get", "/api/v1/analytics/summary", None),
                                   ("post", "/api/v1/optimize/celf", {"budget": 1000}),
                                   ("post", "/api/v1/evaluate/monte-carlo", {"seed_ids": ["user_1"]}),
                                   ("get", "/api/v1/dashboard/summary", None),
                                   ("post", "/api/v1/nlp/score-relevance", {"keywords": ["payments"]}),
                                   ("get", "/api/v1/nlp/capabilities", None)):
            resp = getattr(c, method)(path, headers=hdr, **({"json": body} if body else {}))
            assert resp.status_code == 503, path
            assert "detail" in resp.json()


# ---------------------------------------------------------------- Redis failure
class _BrokenRedis:
    def __getattr__(self, name):
        def fail(*a, **k):
            raise ConnectionError("redis down")
        return fail


def test_redis_failure_does_not_break_results(client, app_state):
    import dataclasses
    cache = app_state.engine.cache
    saved = (app_state.redis, cache.client, app_state.settings)
    try:
        app_state.redis = cache.client = _BrokenRedis()
        app_state.settings = dataclasses.replace(app_state.settings, redis_enabled=True)
        errors_before = cache.errors
        r = client.post("/api/v1/evaluate/monte-carlo",
                        json={"seed_ids": ["user_7"], "num_simulations": 50, "random_seed": 77})
        assert r.status_code == 200
        d = r.json()
        assert d["expected_spread"] >= 1 and d["cached"] is False
        assert cache.errors > errors_before  # the failure was hit and absorbed
        ready = client.get("/ready")
        assert ready.status_code == 200
        assert ready.json()["redis"] == "unavailable" and ready.json()["ready"] is True
    finally:
        app_state.redis, cache.client, app_state.settings = saved


def test_redis_unreachable_at_startup(tmp_path):
    from main import create_app
    s = make_settings(tmp_path, data_dir=str(tmp_path / "none"), redis_enabled=True, redis_host="127.0.0.1",
                      redis_port=1)
    with TestClient(create_app(s)) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/ready").json()["redis"] == "unavailable"


# ---------------------------------------------------------------- DB failure
def test_user_store_failure_returns_503(tmp_path):
    from main import create_app
    with TestClient(create_app(make_settings(tmp_path, data_dir=str(tmp_path / "none")))) as c:
        tok = _login(c).json()["access_token"]
        repo = c.app.state.graphiq.users
        repo.path = str(tmp_path / "missing-dir" / "x.db")  # unreachable
        assert _login(c).status_code == 503
        assert c.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 503
        r = c.get("/ready")
        assert r.status_code == 503 and r.json()["user_store"] is False


# ---------------------------------------------------------------- jobs
def test_compare_job_lifecycle(client):
    r = client.post("/api/v1/optimize/compare/jobs", json={"budget": 5000, "algorithms": ["blii", "celf"]})
    assert r.status_code == 202
    job_id = r.json()["job_id"]
    import time
    for _ in range(300):
        st = client.get(f"/api/v1/jobs/{job_id}").json()
        if st["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.2)
    assert st["status"] == "completed" and set(st["result"]["results"]) == {"blii", "celf"}
    assert client.get("/api/v1/jobs/does-not-exist").status_code == 404


def test_compare_job_cancel_and_owner(client, tmp_path):
    r = client.post("/api/v1/optimize/compare/jobs", json={"budget": 150000})
    job_id = r.json()["job_id"]
    assert client.delete(f"/api/v1/jobs/{job_id}").status_code == 200
    other = TestClient(client.app)
    other.post("/api/auth/register", json={"username": "frank", "password": "s3cret-pass", "email": "frank@x.io"})
    tok = _login(other, "frank", "s3cret-pass").json()["access_token"]
    assert other.get(f"/api/v1/jobs/{job_id}", headers={"Authorization": f"Bearer {tok}"}).status_code == 404


@pytest.mark.parametrize("path,params", [
    ("/api/v1/graph/sample", {"max_nodes": 0}), ("/api/v1/graph/ego/user_1", {"radius": 5}),
    ("/api/v1/graph/neighbors/user_1", {"direction": "sideways"}), ("/api/v1/dashboard/summary", {"top": 101}),
    ("/api/v1/analytics/rankings", {"page_size": 401}),
])
def test_query_limits(client, path, params):
    assert client.get(path, params=params).status_code == 422


def test_committed_openapi_matches_app(client):
    """api-schema.ts is generated from backend/openapi.json; fail if the contract drifts."""
    import json
    import pathlib
    committed = json.loads((pathlib.Path(__file__).resolve().parents[1] / "openapi.json").read_text())
    assert committed == client.app.openapi()


def test_broken_vocabulary_disables_only_nlp(tmp_path, backend_dir):
    from main import create_app
    bad = tmp_path / "vocab.json"
    bad.write_text("{not json")
    s = make_settings(tmp_path, data_dir=backend_dir, nlp_vocabulary_path=str(bad))
    with TestClient(create_app(s)) as c:
        hdr = {"Authorization": f"Bearer {_login(c).json()['access_token']}"}
        r = c.post("/api/v1/nlp/score-relevance", json={"keywords": ["payments"]}, headers=hdr)
        assert r.status_code == 503 and "NLP relevance unavailable" in r.json()["detail"]
        assert c.get("/api/v1/graph/stats", headers=hdr).status_code == 200
