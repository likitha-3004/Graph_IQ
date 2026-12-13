import os
import sys

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from graphiq_data import GenerationConfig, build_graph, generate_dataset  # noqa: E402
from graphiq_data.schema import EDGE_FILE, METADATA_FILE, NODE_FILE  # noqa: E402


@pytest.fixture(scope="session")
def small_cfg():
    return GenerationConfig(seed=7, n_nodes=300)


@pytest.fixture(scope="session")
def small_data(small_cfg):
    nodes, edges = generate_dataset(small_cfg)
    return nodes, edges, build_graph(nodes, edges)


@pytest.fixture(scope="session")
def backend_dir():
    return BACKEND


@pytest.fixture(scope="session")
def full_bundle(backend_dir):
    """The committed 4,500-node dataset, loaded through the production path."""
    for name in (NODE_FILE, EDGE_FILE, METADATA_FILE):
        if not os.path.exists(os.path.join(backend_dir, name)):
            pytest.skip(f"{name} not present; run `python dataset.py generate` first")
    from graphiq_data import load_validated_graph

    return load_validated_graph(backend_dir, strict=False)


def make_settings(tmp_dir, **overrides):
    """Isolated settings for an app instance: temporary SQLite file, Redis off."""
    import os

    from config import Settings

    base = dict(secret_key="test-secret-key-for-pytest-only-000", admin_username="admin",
                admin_password="test-admin-pass", user_db_path=os.path.join(str(tmp_dir), "graphiq.db"),
                legacy_users_file="", redis_enabled=False, log_level="WARNING")
    base.update(overrides)
    return Settings(**base)


@pytest.fixture(scope="session")
def api_settings(tmp_path_factory, full_bundle, backend_dir):
    return make_settings(tmp_path_factory.mktemp("api"), data_dir=backend_dir)


@pytest.fixture(scope="session")
def client(api_settings):
    """Authenticated client on a fully loaded app (graph, engine, analytics)."""
    from fastapi.testclient import TestClient

    from main import create_app

    with TestClient(create_app(api_settings)) as c:
        tok = c.post("/api/auth/login", data={"username": "admin", "password": "test-admin-pass"}).json()["access_token"]
        c.headers.update({"Authorization": f"Bearer {tok}"})
        yield c


@pytest.fixture(scope="session")
def app_state(client):
    return client.app.state.graphiq


@pytest.fixture(scope="session")
def full_opt_ctx(full_bundle):
    """Optimizer context on the committed 4,500-node graph (200 optimizer worlds)."""
    from graphiq_engine import SpreadEngine
    from graphiq_opt import OptContext, louvain_partition

    E = SpreadEngine(full_bundle.graph, dataset_hash=full_bundle.fingerprint)
    return OptContext(E, full_bundle.graph, louvain_partition(full_bundle.graph, 42),
                      opt_simulations=200, opt_seed=101, eval_simulations=1000, eval_seed=2026)


# ── Phase 9: per-category results ────────────────────────────────────────────
# Every test file belongs to one report category. With GRAPHIQ_TEST_REPORT=<path>
# the session writes {category: {total, passed, failed, skipped, failures: [...]}}
# so the test report is generated from a real run, never filled in by hand.
CATEGORIES = {
    "test_generation": "Dataset", "test_graph_structure": "Dataset", "test_validation_and_versioning": "Dataset",
    "test_probability_and_cost": "Dataset", "test_p9_dataset": "Dataset",
    "test_analytics": "Graph analytics", "test_p9_analytics": "Graph analytics",
    "test_engine": "Propagation", "test_p9_propagation": "Propagation",
    "test_optimizers": "Optimization", "test_p9_optimization": "Optimization",
    "test_api_contracts": "Backend API", "test_api_dataset": "Backend API", "test_api_engine": "Backend API",
    "test_api_analytics": "Backend API", "test_p9_api": "Backend API",
    "test_nlp": "NLP",
    "test_security": "Security",
    "test_p9_regression": "Regression",
    "test_p10_campaigns": "Multi-user and jobs",
    "test_p10_performance": "Performance", "test_result_cache": "Performance", "test_user_store_snapshot": "Multi-user and jobs",
    "test_ui_contracts": "Backend API",
}
_P9_RESULTS: dict = {}


def _category(nodeid: str) -> str:
    stem = os.path.splitext(os.path.basename(nodeid.split("::")[0]))[0]
    return CATEGORIES.get(stem, "Other")


def pytest_runtest_logreport(report):
    cat = _P9_RESULTS.setdefault(_category(report.nodeid),
                                 {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "failures": []})
    if report.when == "call" or (report.when == "setup" and not report.passed):
        cat["total"] += 1
        if report.passed:
            cat["passed"] += 1
        elif report.skipped:
            cat["skipped"] += 1
        else:
            cat["failed"] += 1
            cat["failures"].append({"test": report.nodeid, "phase": report.when,
                                    "message": str(report.longrepr).splitlines()[-1][:400] if report.longrepr else ""})


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("GRAPHIQ_TEST_REPORT")
    if not path:
        return
    import json
    existing = {}
    if os.path.exists(path):  # merge batches (the suite may run in several invocations)
        with open(path) as f:
            existing = json.load(f)
    for cat, r in _P9_RESULTS.items():
        e = existing.setdefault(cat, {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "failures": []})
        for k in ("total", "passed", "failed", "skipped"):
            e[k] += r[k]
        e["failures"] += r["failures"]
    with open(path, "w") as f:
        json.dump(existing, f, indent=2, sort_keys=True)
