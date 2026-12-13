"""
Recapture tests/fixtures/api/*.json from the real FastAPI app (in-process, no server needed).

    cd backend && python ../b2b-influencer-dashboard/tests/fixtures/capture.py

Uses a throwaway SQLite file and a test-only secret; the captured login token is
replaced by "test-token".
"""
import json
import os
import sys
import tempfile
import time

BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "api")
sys.path.insert(0, BACKEND)
sys.path.insert(0, os.path.join(BACKEND, "tests"))
os.chdir(BACKEND)

from fastapi.testclient import TestClient  # noqa: E402

from conftest import make_settings  # noqa: E402
from main import create_app  # noqa: E402


def save(name, r, code=200):
    assert r.status_code == code, (name, r.status_code, r.text[:300])
    body = r.json()
    if name == "login":
        body["access_token"] = "test-token"
    with open(os.path.join(OUT, f"{name}.json"), "w") as f:
        json.dump(body, f, indent=1)


def capture_ui(c, h):
    """Fixtures added by the UI audit (dashboard, communities, search, comparison failures)."""
    save("dashboard", c.get("/api/v1/dashboard/summary", params={"top": 8}, headers=h))
    save("community_detail", c.get("/api/v1/analytics/communities/0", headers=h))
    save("community_members", c.get("/api/v1/analytics/rankings", params={
        "rank_by": "influence_score", "community_id": 0, "active_only": "false", "page_size": 20}, headers=h))
    save("rankings_ui", c.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "page_size": 25}, headers=h))
    save("rankings_degree", c.get("/api/v1/analytics/rankings", params={
        "rank_by": "degree_centrality", "page_size": 25}, headers=h))
    save("rankings_search", c.get("/api/v1/analytics/rankings", params={
        "rank_by": "influence_score", "search": "user_10", "page_size": 25}, headers=h))
    save("rankings_search_none", c.get("/api/v1/analytics/rankings", params={
        "rank_by": "influence_score", "search": "no-such-creator", "page_size": 25}, headers=h))
    save("compare", c.post("/api/v1/optimize/compare", json={"budget": 30000}, headers=h))
    # frontend redesign: methodology, engine, marginal gain, filters, admin
    save("analytics_summary", c.get("/api/v1/analytics/summary", headers=h))
    save("graph_stats", c.get("/api/v1/graph/stats", headers=h))
    save("engine_info", c.get("/api/v1/engine/info", headers=h))
    save("marginal_gain", c.post("/api/v1/evaluate/marginal-gain", json={"seed_ids": ["user_3153", "user_618"],
                                 "candidate_id": "user_4120", "num_simulations": 200, "random_seed": 2026}, headers=h))
    save("rankings_cost", c.get("/api/v1/analytics/rankings", params={"rank_by": "influence_score", "min_cost": 2000,
                                "max_cost": 6000, "min_influence_score": 0.1, "page_size": 25}, headers=h))
    save("neighbors_user_3153", c.get("/api/v1/graph/neighbors/user_3153", params={"direction": "out", "page_size": 10}, headers=h))
    save("ego_out_user_3153", c.get("/api/v1/graph/ego/user_3153", params={"radius": 1, "max_nodes": 30, "direction": "out"}, headers=h))
    c.post("/api/auth/register", json={"username": "analyst", "password": "Review-graph-9", "email": "analyst@example.org"})
    save("admin_users", c.get("/api/admin/users", headers=h))
    save("monte_carlo_two", c.post("/api/v1/evaluate/monte-carlo", json={"seed_ids": ["user_3153", "user_618"],
                                   "num_simulations": 200, "random_seed": 2026}, headers=h))
    # one optimizer failing: the real comparison service with BLII patched to raise
    from graphiq_opt import algorithms as algs
    original = algs.OPTIMIZERS["blii"]

    def boom(*a, **k):
        raise RuntimeError("injected failure for the fixture")
    algs.OPTIMIZERS["blii"] = boom
    try:
        save("compare_partial", c.post("/api/v1/optimize/compare", json={"budget": 30001}, headers=h))
    finally:
        algs.OPTIMIZERS["blii"] = original


def main():
    os.makedirs(OUT, exist_ok=True)
    s = make_settings(tempfile.mkdtemp(), data_dir=BACKEND)
    with TestClient(create_app(s)) as c:
        if "--ui" in sys.argv:
            tok = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"})
            capture_ui(c, {"Authorization": f"Bearer {tok.json()['access_token']}"})
            print("captured UI-audit fixtures into", OUT)
            return
        save("health", c.get("/health"))
        save("ready", c.get("/ready"))
        tok = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"})
        save("login", tok)
        h = {"Authorization": f"Bearer {tok.json()['access_token']}"}
        save("me", c.get("/api/auth/me", headers=h))
        save("niches", c.get("/api/v1/niches", headers=h))
        save("metadata", c.get("/api/v1/dataset/metadata", headers=h))
        opt = c.post("/api/v1/optimize/celf", json={"budget": 30000}, headers=h)
        save("optimize_celf", opt)
        save("compare", c.post("/api/v1/optimize/compare", json={"budget": 30000}, headers=h))
        seeds = opt.json()["seed_ids"]
        save("monte_carlo", c.post("/api/v1/evaluate/monte-carlo",
                                   json={"seed_ids": seeds, "num_simulations": 200, "random_seed": 2026}, headers=h))
        smp = c.get("/api/v1/graph/sample", params={"max_nodes": 40, "hubs": 3}, headers=h)
        save("graph_sample", smp)
        hub = smp.json()["meta"]["hubs"][0]
        save("ego", c.get(f"/api/v1/graph/ego/{hub}", params={"radius": 1, "max_nodes": 20}, headers=h))
        save("neighbors_out", c.get(f"/api/v1/graph/neighbors/{hub}", params={"direction": "out", "page_size": 10}, headers=h))
        save("node_details", c.get(f"/api/v1/analytics/nodes/{hub}", headers=h))
        e = smp.json()["edges"][0]
        save("edge_details", c.get(f"/api/v1/graph/edges/{e['source']}/{e['target']}", headers=h))
        save("communities", c.get("/api/v1/analytics/communities", params={"page_size": 200}, headers=h))
        save("nlp_capabilities", c.get("/api/v1/nlp/capabilities", headers=h))
        body = {"keywords": ["UPI", "quantum computing"], "top_n": 5}
        save("relevance_upi", c.post("/api/v1/nlp/score-relevance", json={**body, "min_score": 0}, headers=h))
        save("relevance_upi_07", c.post("/api/v1/nlp/score-relevance", json={**body, "min_score": 0.7}, headers=h))
        save("register", c.post("/api/auth/register", json={"username": "newuser", "password": "s3cret-pass",
                                                            "email": "newuser@example.org"}), 201)
        save("err_422_budget", c.post("/api/v1/optimize/celf", json={"budget": -1}, headers=h), 422)
        save("err_404_node", c.get("/api/v1/graph/ego/nope", headers=h), 404)
        save("err_401", c.get("/api/auth/me", headers={"Authorization": "Bearer bad"}), 401)
        job = c.post("/api/v1/optimize/compare/jobs", json={"budget": 30000, "algorithms": ["celf", "blii"]}, headers=h)
        save("job_created", job, 202)
        for _ in range(240):
            st = c.get(f"/api/v1/jobs/{job.json()['job_id']}", headers=h)
            if st.json()["status"] in ("completed", "failed", "cancelled"):
                break
            time.sleep(0.5)
        save("job_completed", st)
    print("captured", len(os.listdir(OUT)), "fixtures into", OUT)


if __name__ == "__main__":
    main()
