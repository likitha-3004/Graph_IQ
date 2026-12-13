"""
Phase 10 — campaigns, ownership, run history, jobs (retries, orphan detection)
and the concurrency limit, on the real app and the 4,500-node graph.
"""
import json
import os
import subprocess
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

from conftest import make_settings


def user_client(client, name):
    """A second authenticated client on the same app (separate identity, shared graph)."""
    c = TestClient(client.app)
    pw = "Campaign2026Secure"
    c.post("/api/auth/register", json={"username": name, "email": f"{name}@example.com", "password": pw})
    tok = c.post("/api/auth/login", data={"username": name, "password": pw}).json()["access_token"]
    c.headers.update({"Authorization": f"Bearer {tok}"})
    return c


@pytest.fixture(scope="module")
def alice(client):
    return user_client(client, "p10alice")


@pytest.fixture(scope="module")
def bob(client):
    return user_client(client, "p10bob")


def new_campaign(c, **kw):
    body = {"name": "Fintech launch", "budget": 30000, "industry_filter": "FinTech", "keywords": ["payments"],
            "algorithm": "celf", **kw}
    r = c.post("/api/v1/campaigns", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def wait_job(c, job_id, timeout=120):
    for _ in range(int(timeout / 0.2)):
        st = c.get(f"/api/v1/jobs/{job_id}").json()
        if st["status"] in ("completed", "failed", "cancelled"):
            return st
        time.sleep(0.2)
    raise AssertionError("job did not finish")


# ── CRUD and validation ────────────────────────────────────────────────────
def test_create_list_get_update_delete(alice):
    camp = new_campaign(alice, description="UPI checkout")
    cid = camp["campaign_id"]
    assert camp["owner"] == "p10alice" and camp["budget"] == 30000
    assert camp["config"] == {"niche_filter": None, "industry_filter": "FinTech", "max_seeds": None, "active_only": True,
                              "locked_seed_ids": [], "keywords": ["payments"], "algorithm": "celf"}
    assert camp["portfolio"] == [] and camp["recent_runs"] == []
    assert cid in [x["campaign_id"] for x in alice.get("/api/v1/campaigns").json()["items"]]
    u = alice.patch(f"/api/v1/campaigns/{cid}", json={"budget": 40000, "algorithm": "blii", "industry_filter": None})
    assert u.status_code == 200
    assert u.json()["budget"] == 40000 and u.json()["config"]["algorithm"] == "blii"
    assert u.json()["config"]["industry_filter"] is None and u.json()["config"]["keywords"] == ["payments"]
    assert alice.get(f"/api/v1/campaigns/{cid}").json()["budget"] == 40000
    d = alice.delete(f"/api/v1/campaigns/{cid}")
    assert d.status_code == 200 and d.json() == {"campaign_id": cid, "deleted": True}
    assert alice.get(f"/api/v1/campaigns/{cid}").status_code == 404


@pytest.mark.parametrize("body", [
    {"name": "", "budget": 1000}, {"name": "x", "budget": 0}, {"name": "x", "budget": -5},
    {"name": "x", "budget": 1e12}, {"name": "x"}, {"name": "x", "budget": 1000, "algorithm": "graphsage"},
    {"name": "x", "budget": 1000, "industry_filter": "Underwater Basket Weaving"},
    {"name": "x", "budget": 1000, "locked_seed_ids": ["ghost"]}, {"name": "x", "budget": 1000, "keywords": ["a", "A"]},
    {"name": "x", "budget": 1000, "unknown": 1},
], ids=lambda b: json.dumps(b)[:50])
def test_invalid_campaigns_are_422(alice, body):
    assert alice.post("/api/v1/campaigns", json=body).status_code == 422


# ── ownership ──────────────────────────────────────────────────────────────
def test_users_cannot_see_or_touch_each_others_campaigns(alice, bob):
    cid = new_campaign(alice)["campaign_id"]
    run = alice.post(f"/api/v1/campaigns/{cid}/optimize", json={}).json()["run"]["run_id"]
    assert cid not in [x["campaign_id"] for x in bob.get("/api/v1/campaigns").json()["items"]]
    for method, path, body in [
        ("GET", f"/api/v1/campaigns/{cid}", None), ("PATCH", f"/api/v1/campaigns/{cid}", {"budget": 1}),
        ("DELETE", f"/api/v1/campaigns/{cid}", None), ("POST", f"/api/v1/campaigns/{cid}/optimize", {}),
        ("POST", f"/api/v1/campaigns/{cid}/simulate", {}), ("POST", f"/api/v1/campaigns/{cid}/relevance", None),
        ("POST", f"/api/v1/campaigns/{cid}/compare/jobs", {}), ("PUT", f"/api/v1/campaigns/{cid}/portfolio", {"run_id": run}),
        ("GET", f"/api/v1/campaigns/{cid}/runs", None), ("GET", f"/api/v1/campaigns/{cid}/runs/{run}", None),
    ]:
        r = bob.request(method, path, json=body)
        assert r.status_code == 404, (method, path, r.status_code)      # not 403: existence is not revealed
    # and nothing changed for alice
    det = alice.get(f"/api/v1/campaigns/{cid}").json()
    assert det["budget"] == 30000 and len(det["recent_runs"]) == 1


def test_campaign_requires_authentication(client):
    anon = TestClient(client.app)
    assert anon.get("/api/v1/campaigns").status_code == 401
    assert anon.post("/api/v1/campaigns", json={"name": "x", "budget": 1000}).status_code == 401


# ── runs equal the stateless endpoints ─────────────────────────────────────
def test_optimize_run_is_saved_selected_and_matches_direct_call(alice):
    cid = new_campaign(alice)["campaign_id"]
    r = alice.post(f"/api/v1/campaigns/{cid}/optimize", json={"algorithm": "celf_pp"})
    assert r.status_code == 200
    body = r.json()
    direct = alice.post("/api/v1/optimize/celf-plus-plus", json={"budget": 30000, "industry_filter": "FinTech"}).json()
    assert body["optimization"]["seed_ids"] == direct["seed_ids"]
    assert body["optimization"]["expected_ic_spread"] == direct["expected_ic_spread"]
    run = body["run"]
    assert run["kind"] == "optimization" and run["algorithm"] == "celf_pp" and run["status"] == "completed"
    assert run["total_cost"] <= 30000 and run["seed_count"] == len(direct["seed_ids"])
    det = alice.get(f"/api/v1/campaigns/{cid}").json()
    assert [p["influencer_id"] for p in det["portfolio"]] == direct["seed_ids"]
    assert det["portfolio_run_id"] == run["run_id"]
    assert det["portfolio_total_cost"] == pytest.approx(direct["total_cost"], abs=0.05)
    full = alice.get(f"/api/v1/campaigns/{cid}/runs/{run['run_id']}").json()
    assert full["optimization"]["seed_ids"] == direct["seed_ids"]


def test_simulate_saved_and_matches_direct_monte_carlo(alice):
    cid = new_campaign(alice)["campaign_id"]
    alice.post(f"/api/v1/campaigns/{cid}/optimize", json={})
    seeds = [p["influencer_id"] for p in alice.get(f"/api/v1/campaigns/{cid}").json()["portfolio"]]
    s = alice.post(f"/api/v1/campaigns/{cid}/simulate", json={"num_simulations": 300, "random_seed": 9})
    assert s.status_code == 200
    direct = alice.post("/api/v1/evaluate/monte-carlo", json={"seed_ids": seeds, "num_simulations": 300,
                                                               "random_seed": 9}).json()
    assert s.json()["simulation"]["expected_spread"] == direct["expected_spread"]
    assert s.json()["run"]["seed_ids"] == seeds and s.json()["run"]["simulation_count"] == 300
    hist = alice.get(f"/api/v1/campaigns/{cid}/runs").json()
    assert [x["kind"] for x in hist["items"]] == ["simulation", "optimization"]       # newest first
    assert alice.get(f"/api/v1/campaigns/{cid}/runs", params={"kind": "simulation"}).json()["count"] == 1


def test_simulate_without_portfolio_is_422(alice):
    cid = new_campaign(alice)["campaign_id"]
    assert alice.post(f"/api/v1/campaigns/{cid}/simulate", json={}).status_code == 422


def test_relevance_run(alice):
    cid = new_campaign(alice)["campaign_id"]
    r = alice.post(f"/api/v1/campaigns/{cid}/relevance")
    assert r.status_code == 200 and r.json()["relevance"]["total_matches"] > 0
    for it in r.json()["relevance"]["items"]:
        assert "FinTech" in (it.get("industry") or "FinTech")


def test_select_portfolio_from_run_or_ids(alice, app_state):
    cid = new_campaign(alice)["campaign_id"]
    r1 = alice.post(f"/api/v1/campaigns/{cid}/optimize", json={"algorithm": "blii"}).json()["run"]
    r2 = alice.post(f"/api/v1/campaigns/{cid}/optimize", json={"algorithm": "growth_recency"}).json()["run"]
    assert alice.get(f"/api/v1/campaigns/{cid}").json()["portfolio_run_id"] == r2["run_id"]
    det = alice.put(f"/api/v1/campaigns/{cid}/portfolio", json={"run_id": r1["run_id"]}).json()
    assert det["portfolio_run_id"] == r1["run_id"] and [p["influencer_id"] for p in det["portfolio"]] == r1["seed_ids"]
    G = app_state.bundle.graph
    cheap = sorted((v for v in G if G.nodes[v]["account_active"]), key=lambda v: G.nodes[v]["cost_quote"])[:2]
    assert alice.put(f"/api/v1/campaigns/{cid}/portfolio", json={"seed_ids": cheap}).status_code == 200
    dear = sorted(G, key=lambda v: -G.nodes[v]["cost_quote"])[:3]
    assert alice.put(f"/api/v1/campaigns/{cid}/portfolio", json={"seed_ids": dear}).status_code == 422   # over budget
    assert alice.put(f"/api/v1/campaigns/{cid}/portfolio", json={"seed_ids": ["ghost"]}).status_code == 422
    assert alice.put(f"/api/v1/campaigns/{cid}/portfolio", json={}).status_code == 422
    sim = alice.post(f"/api/v1/campaigns/{cid}/simulate", json={"num_simulations": 50}).json()["run"]
    assert alice.put(f"/api/v1/campaigns/{cid}/portfolio", json={"run_id": sim["run_id"]}).status_code == 422


# ── comparison jobs linked to campaigns ────────────────────────────────────
def test_campaign_comparison_job_is_owned_and_saved(alice, bob):
    cid = new_campaign(alice, budget=15000)["campaign_id"]
    r = alice.post(f"/api/v1/campaigns/{cid}/compare/jobs", json={"algorithms": ["blii", "celf"]})
    assert r.status_code == 202
    job = r.json()
    assert job["campaign_id"] == cid and job["run_id"]
    assert bob.get(f"/api/v1/jobs/{job['job_id']}").status_code == 404
    assert bob.delete(f"/api/v1/jobs/{job['job_id']}").status_code == 404
    assert job["job_id"] not in [j["job_id"] for j in bob.get("/api/v1/jobs").json()["items"]]
    st = wait_job(alice, job["job_id"])
    assert st["status"] == "completed" and st["campaign_id"] == cid and st["duration_s"] >= 0
    run = alice.get(f"/api/v1/campaigns/{cid}/runs/{job['run_id']}").json()
    assert run["run"]["status"] == "completed" and run["run"]["kind"] == "comparison"
    assert run["run"]["leader"] == st["result"]["ranking_by_expected_spread"][0]
    assert set(run["comparison"]["results"]) == {"blii", "celf"}
    assert job["job_id"] in [j["job_id"] for j in alice.get("/api/v1/jobs").json()["items"]]


# ── retries ────────────────────────────────────────────────────────────────
def test_failed_job_retry_is_safe_and_idempotent(alice, bob, monkeypatch):
    from services import optimization_service as osvc
    real = osvc.compare
    monkeypatch.setattr(osvc, "compare", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("transient")))
    cid = new_campaign(alice, budget=8000)["campaign_id"]
    job = alice.post(f"/api/v1/campaigns/{cid}/compare/jobs", json={"algorithms": ["blii"]}).json()
    st = wait_job(alice, job["job_id"])
    assert st["status"] == "failed" and "transient" in st["error"]
    assert alice.get(f"/api/v1/campaigns/{cid}/runs/{job['run_id']}").json()["run"]["status"] == "failed"
    monkeypatch.setattr(osvc, "compare", real)
    assert bob.post(f"/api/v1/jobs/{job['job_id']}/retry").status_code == 404           # not the owner
    r1 = alice.post(f"/api/v1/jobs/{job['job_id']}/retry")
    assert r1.status_code == 202 and r1.json()["retry_of"] == job["job_id"] and r1.json()["attempt"] == 2
    r2 = alice.post(f"/api/v1/jobs/{job['job_id']}/retry")
    assert r2.json()["job_id"] == r1.json()["job_id"]                                  # idempotent
    done = wait_job(alice, r1.json()["job_id"])
    assert done["status"] == "completed" and done["retry_of"] == job["job_id"]
    assert alice.post(f"/api/v1/jobs/{r1.json()['job_id']}/retry").status_code == 422  # completed jobs are not retried
    kinds = [x["status"] for x in alice.get(f"/api/v1/campaigns/{cid}/runs").json()["items"]]
    assert sorted(kinds) == ["completed", "failed"]


# ── persistence and deletion ───────────────────────────────────────────────
def test_campaigns_persist_across_app_restart(tmp_path, backend_dir):
    from main import create_app
    s = make_settings(tmp_path, data_dir=backend_dir, metrics_cache_dir=str(tmp_path / "cache"))
    with TestClient(create_app(s)) as c:
        tok = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        cid = c.post("/api/v1/campaigns", json={"name": "Persist", "budget": 9000}, headers=h).json()["campaign_id"]
        rid = c.post(f"/api/v1/campaigns/{cid}/optimize", json={}, headers=h).json()["run"]["run_id"]
    with TestClient(create_app(s)) as c:                       # new process state, same database
        tok = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        det = c.get(f"/api/v1/campaigns/{cid}", headers=h).json()
        assert det["portfolio_run_id"] == rid and det["recent_runs"][0]["run_id"] == rid
        assert c.app.state.graphiq.metrics_source == "cache"     # second start loaded the metrics


def test_delete_removes_runs_and_cancels_jobs(alice, app_state):
    cid = new_campaign(alice, budget=60000)["campaign_id"]
    alice.post(f"/api/v1/campaigns/{cid}/optimize", json={})
    job = alice.post(f"/api/v1/campaigns/{cid}/compare/jobs", json={}).json()
    assert alice.delete(f"/api/v1/campaigns/{cid}").status_code == 200
    repo = app_state.users
    assert repo.list_runs(cid, "p10alice") == []
    st = wait_job(alice, job["job_id"])
    assert st["status"] in ("cancelled", "completed")         # completed only if it finished before the delete
    if st["status"] == "cancelled":
        assert st["cancel_requested"]


# ── orphaned jobs (the Phase 10 multi-worker fix) ──────────────────────────
def test_startup_fails_only_jobs_whose_worker_is_gone(tmp_path):
    from database import UserRepository
    from database.user_repository import _proc_start
    repo = UserRepository(str(tmp_path / "j.db"))
    repo.initialise()
    sib = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        import socket
        host = socket.gethostname()
        repo.create_job("live", "compare", "u", {})
        repo.create_job("dead", "compare", "u", {})
        repo.create_job("legacy", "compare", "u", {})
        repo.update_job("live", worker_id=f"{host}:{sib.pid}:{_proc_start(sib.pid)}", status="running")
        repo.update_job("dead", worker_id=f"{host}:999999:1", status="running")
        repo.update_job("legacy", worker_id=None)
        assert repo.fail_interrupted_jobs() == 2
        assert repo.get_job("live")["status"] == "running"          # sibling worker still alive: untouched
        assert repo.get_job("dead")["status"] == "failed" and repo.get_job("legacy")["status"] == "failed"
        # a reused pid with a different start time is a different process
        repo.update_job("live", worker_id=f"{host}:{sib.pid}:1")
        if _proc_start(sib.pid):
            assert repo.fail_interrupted_jobs() == 1
    finally:
        sib.kill()


# ── concurrency limit ──────────────────────────────────────────────────────
def test_concurrent_optimizations_are_bounded(client):
    from services import optimization_service as osvc
    st = client.app.state.graphiq
    old = (st.settings.max_concurrent_optimizations, st.settings.optimization_queue_timeout_s)
    osvc._SLOTS.pop(id(st), None)
    st.settings.max_concurrent_optimizations, st.settings.optimization_queue_timeout_s = 1, 0.3
    hold, release = threading.Event(), threading.Event()

    def occupy():
        with osvc.slot(st):
            hold.set()
            release.wait(10)
    t = threading.Thread(target=occupy)
    t.start()
    try:
        hold.wait(5)
        r = client.post("/api/v1/optimize/celf", json={"budget": 10000})
        assert r.status_code == 503 and "background job" in r.json()["detail"]
    finally:
        release.set()
        t.join()
        st.settings.max_concurrent_optimizations, st.settings.optimization_queue_timeout_s = old
        osvc._SLOTS.pop(id(st), None)
    assert client.post("/api/v1/optimize/celf", json={"budget": 10000}).status_code == 200
