"""System and dataset endpoints."""


def test_health_contract(client):
    h = client.get("/health").json()
    assert set(h) == {"status", "version", "graph_loaded", "uptime_s"}
    assert h["status"] == "ok" and h["graph_loaded"] is True


def test_ready(client, full_bundle):
    r = client.get("/ready")
    assert r.status_code == 200
    d = r.json()
    assert d["ready"] and d["user_store"] and d["redis"] == "disabled"
    assert d["dataset_version"] == full_bundle.dataset_version
    assert d["data_validation_status"] in ("passed", "passed_with_warnings")
    assert len(d["optimizers"]) == 7


def test_metadata_endpoint(client, full_bundle):
    m = client.get("/api/v1/dataset/metadata").json()
    for key in ("dataset_version", "num_nodes", "num_edges", "generation_seed", "generated_at", "validation_status"):
        assert key in m
    assert m["fingerprint"] == full_bundle.fingerprint and m["synthetic"] is True


def test_validation_and_stats(client):
    v = client.get("/api/v1/dataset/validation").json()
    assert v["status"] in ("passed", "passed_with_warnings") and not v["failed"]
    s = client.get("/api/v1/graph/stats").json()
    assert s["num_nodes"] == 4500 and s["is_dag"] is False and "industry_distribution" in s


def test_taxonomy(client):
    t = client.get("/api/v1/niches").json()
    assert len(t["niches"]) >= 10 and "FinTech" in t["industries"] and "LinkedIn" in t["platforms"]
    assert all(n in t["niches"] for ns in t["industry_niches"].values() for n in ns)


def test_endpoints_require_auth(client):
    from fastapi.testclient import TestClient

    anon = TestClient(client.app)
    for path in ("/api/v1/dataset/metadata", "/api/v1/graph/stats", "/api/v1/analytics/rankings", "/api/auth/me"):
        r = anon.get(path)
        assert r.status_code == 401 and r.headers.get("www-authenticate") == "Bearer"
    assert anon.get("/api/v1/graph/stats", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
