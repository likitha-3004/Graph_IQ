"""
HTTP latency of the main endpoints against a running GraphIQ server.

    python benchmarks/bench_api.py --base http://127.0.0.1:8000 --out results/api.json

Registers a throwaway user, then times each request with a fresh connection
(stdlib urllib, no client-side caching). Reports min / p50 / p95 / mean in ms.
Run it against a server with Redis disabled to measure computation, not cache hits.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
import urllib.parse
import urllib.request
import uuid


def call(base, method, path, token=None, body=None, form=None, timeout=300):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        payload = r.read()
        status = r.status
    return (time.perf_counter() - t) * 1000, status, json.loads(payload or b"null")


def stats(ms):
    s = sorted(ms)
    p = lambda q: s[min(len(s) - 1, int(round(q * (len(s) - 1))))]
    return {"n": len(s), "min_ms": round(s[0], 1), "p50_ms": round(p(0.5), 1), "p95_ms": round(p(0.95), 1),
            "mean_ms": round(statistics.fmean(s), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--repeat", type=int, default=15)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    u = f"bench_{uuid.uuid4().hex[:8]}"
    pw = "Benchmark2026Secure"
    call(base, "POST", "/api/auth/register", body={"username": u, "email": f"{u}@example.com", "password": pw})
    _, _, tok = call(base, "POST", "/api/auth/login", form={"username": u, "password": pw})
    token = tok["access_token"]
    _, _, celf = call(base, "POST", "/api/v1/optimize/celf", token, {"budget": 50000})
    seeds = celf["seed_ids"]

    plan = [
        ("GET /health", "GET", "/health", None, a.repeat),
        ("GET /ready", "GET", "/ready", None, a.repeat),
        ("GET /api/v1/graph/stats", "GET", "/api/v1/graph/stats", None, a.repeat),
        ("GET /api/v1/analytics/rankings (50)", "GET", "/api/v1/analytics/rankings?page_size=50", None, a.repeat),
        ("GET /api/v1/graph/sample (120)", "GET", "/api/v1/graph/sample?max_nodes=120", None, a.repeat),
        ("POST /api/v1/optimize (BLII, 50k)", "POST", "/api/v1/optimize", {"budget": 50000}, 5),
        ("POST /api/v1/optimize/celf (50k)", "POST", "/api/v1/optimize/celf", {"budget": 50000}, 5),
        ("POST /api/v1/optimize/celf-plus-plus (50k)", "POST", "/api/v1/optimize/celf-plus-plus", {"budget": 50000}, 5),
        ("POST /api/v1/optimize/community (50k)", "POST", "/api/v1/optimize/community", {"budget": 50000}, 5),
        ("POST /api/v1/evaluate/monte-carlo (91 seeds, 500)", "POST", "/api/v1/evaluate/monte-carlo",
         {"seed_ids": seeds, "num_simulations": 500, "random_seed": 7}, a.repeat),
        ("POST /api/v1/nlp/score-relevance", "POST", "/api/v1/nlp/score-relevance", {"keywords": ["payments"]}, a.repeat),
        ("POST /api/v1/optimize/compare (all 7, 50k)", "POST", "/api/v1/optimize/compare", {"budget": 50000}, 2),
    ]
    out = {"base": base, "endpoints": {}}
    for name, method, path, body, n in plan:
        ms = []
        for _ in range(n):
            t, status, _ = call(base, method, path, token if path.startswith("/api") else None, body)
            assert status == 200, (name, status)
            ms.append(t)
        out["endpoints"][name] = stats(ms)
        print(f"{name:52} p50 {out['endpoints'][name]['p50_ms']:9.1f} ms   p95 {out['endpoints'][name]['p95_ms']:9.1f} ms")
    if a.out:
        with open(a.out, "w") as f:
            json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
