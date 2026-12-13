"""Phase 8: configuration validation, CORS, 401/403, bcrypt limits, JWT claims, migrations, Redis."""
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from jose import jwt

from conftest import make_settings
from config import JWT_AUDIENCE, JWT_ISSUER, ConfigError, Settings

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOOD_KEY = "k" * 40


def _app(tmp_path, **kw):
    from main import create_app
    kw.setdefault("data_dir", str(tmp_path / "no-graph"))
    return TestClient(create_app(make_settings(tmp_path, **kw)))


def _login(c, user, pw):
    return c.post("/api/auth/login", data={"username": user, "password": pw})


def _register(c, user, pw="s3cret-pass", email=None):
    return c.post("/api/auth/register", json={"username": user, "password": pw, "email": email or f"{user}@example.org"})


# ---------------------------------------------------------------- configuration
@pytest.mark.parametrize("kw,needle", [
    ({"secret_key": ""}, "SECRET_KEY is not set"),
    ({"secret_key": "short"}, "at least 32"),
    ({"secret_key": "REPLACE_WITH_RANDOM_SECRET_0123456789abcdef"}, "placeholder"),
    ({"cors_origins": ["*"]}, "'*' is not allowed"),
    ({"cors_origins": ["localhost:3000"]}, "must look like"),
    ({"environment": "production", "cors_origins": []}, "must be set in production"),
    ({"environment": "production", "cors_origins": ["http://dash.example.net"]}, "https in production"),
    ({"admin_username": "admin", "admin_password": ""}, "or neither"),
    ({"admin_username": "admin", "admin_password": "short1"}, "at least 12"),
    ({"admin_username": "admin", "admin_password": "é" * 40}, "72 bytes"),
    ({"access_token_expire_minutes": 60 * 24 * 30}, "ACCESS_TOKEN_EXPIRE_MINUTES"),
    ({"jwt_algorithm": "none"}, "ALGORITHM"),
    ({"spread_cache_ttl": 0}, "SPREAD_CACHE_TTL"),
])
def test_unsafe_configuration_is_refused(kw, needle):
    base = dict(secret_key=GOOD_KEY)
    base.update(kw)
    with pytest.raises(ConfigError) as e:
        Settings(**base).validate()
    assert needle in str(e.value)
    if base["secret_key"] and len(base["secret_key"]) >= 8:
        assert base["secret_key"] not in str(e.value)  # never echo secret values


def test_defaults_contain_no_secrets():
    d = Settings()
    assert d.secret_key == "" and d.admin_username == "" and d.admin_password == "" and d.redis_password == ""
    assert d.legacy_users_file == ""
    Settings(secret_key=GOOD_KEY).validate()  # development defaults are valid once a key is supplied
    assert Settings(secret_key=GOOD_KEY).effective_cors_origins() == ["http://localhost:3000", "http://127.0.0.1:3000"]


def test_env_example_has_placeholders_only():
    keys = {}
    for line in open(os.path.join(BACKEND, ".env.example"), encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            keys[k] = v
    for k in ("SECRET_KEY", "ADMIN_PASSWORD", "REDIS_PASSWORD"):
        assert keys.get(k, "") in ("",) or keys[k].startswith("REPLACE_WITH"), k
    assert not any(k.startswith("NEO4J") for k in keys)


def test_importing_main_needs_no_secret_but_serving_does(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SECRET_KEY", "ADMIN_"))}
    shutil.copytree(BACKEND, tmp_path / "b", ignore=shutil.ignore_patterns(".env", "data", "*.csv", "__pycache__", ".pytest_cache"))
    ok = subprocess.run([sys.executable, "-c", "import main"], cwd=tmp_path / "b", env=env, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    bad = subprocess.run([sys.executable, "-c", "import main; main.app"], cwd=tmp_path / "b", env=env,
                         capture_output=True, text=True)
    assert bad.returncode != 0 and "SECRET_KEY is not set" in bad.stderr


# ---------------------------------------------------------------- CORS
def test_cors_allows_only_trusted_origins(tmp_path):
    with _app(tmp_path, cors_origins=["https://dash.example.org"]) as c:
        pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}
        ok = c.options("/api/auth/login", headers={"Origin": "https://dash.example.org", **pre})
        assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "https://dash.example.org"
        assert ok.headers["access-control-allow-credentials"] == "true"
        bad = c.options("/api/auth/login", headers={"Origin": "https://evil.example.com", **pre})
        assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers
        simple = c.get("/health", headers={"Origin": "https://evil.example.com"})
        assert "access-control-allow-origin" not in simple.headers
        assert simple.headers["x-content-type-options"] == "nosniff"


# ---------------------------------------------------------------- passwords
def test_bcrypt_72_byte_limit_is_a_validation_error(tmp_path):
    with _app(tmp_path) as c:
        long_ascii = "a1" * 37  # 74 bytes
        long_utf8 = "é1" * 25  # 50 characters, 75 bytes
        assert _login(c, "admin", long_ascii).status_code == 422
        assert _login(c, "admin", long_utf8).status_code == 422
        assert _register(c, "eve", long_utf8).status_code == 422
        r = _register(c, "eve", "é" * 30 + "1a")  # 32 characters, 62 bytes: allowed
        assert r.status_code == 201, r.text


@pytest.mark.parametrize("body", [
    {"username": "gina", "password": "onlyletters", "email": "g@example.org"},
    {"username": "gina", "password": "12345678", "email": "g@example.org"},
    {"username": "gina", "password": "gina12345", "email": "g@example.org"},
    {"username": "gina", "password": " s3cret-pass", "email": "g@example.org"},
    {"username": "gina", "password": "s3cret-pass"},
    {"username": "gina", "password": "s3cret-pass", "email": "not-an-email"},
])
def test_registration_validation(tmp_path, body):
    with _app(tmp_path) as c:
        assert c.post("/api/auth/register", json=body).status_code == 422


# ---------------------------------------------------------------- 401 / 403
def test_401_versus_403_and_admin_endpoints(tmp_path):
    with _app(tmp_path) as c:
        assert c.get("/api/admin/users").status_code == 401
        tok_user = _register(c, "harry").json()["access_token"]
        hu = {"Authorization": f"Bearer {tok_user}"}
        r = c.get("/api/admin/users", headers=hu)
        assert r.status_code == 403 and "www-authenticate" not in r.headers
        tok_admin = _login(c, "admin", "test-admin-pass").json()["access_token"]
        ha = {"Authorization": f"Bearer {tok_admin}"}
        users = c.get("/api/admin/users", headers=ha).json()
        assert {u["username"] for u in users["items"]} == {"admin", "harry"}
        assert all("password" not in k for u in users["items"] for k in u)
        assert c.post("/api/admin/users/admin/disable", headers=ha).status_code == 422  # not yourself
        assert c.post("/api/admin/users/nobody/disable", headers=ha).status_code == 404
        assert c.post("/api/admin/users/harry/disable", headers=ha).json()["disabled"] is True
        assert c.get("/api/auth/me", headers=hu).status_code == 403  # existing token stops working
        assert _login(c, "harry", "s3cret-pass").status_code == 403
        c.post("/api/admin/users/harry/enable", headers=ha)
        assert c.get("/api/auth/me", headers=hu).status_code == 200


def test_no_admin_is_provisioned_without_environment(tmp_path):
    with _app(tmp_path, admin_username="", admin_password="") as c:
        assert _login(c, "admin", "test-admin-pass").status_code == 401
        repo = c.app.state.graphiq.users
        assert repo.count_users() == 0


def test_unknown_user_and_wrong_password_are_indistinguishable(tmp_path):
    with _app(tmp_path) as c:
        a = _login(c, "nobody", "s3cret-pass")
        b = _login(c, "admin", "wrong-pass-1")
        assert a.status_code == b.status_code == 401 and a.json() == b.json()


# ---------------------------------------------------------------- JWT claims
def _forge(**overrides):
    now = datetime.now(timezone.utc)
    claims = {"sub": "admin", "jti": "x1", "iat": int(now.timestamp()), "nbf": int(now.timestamp()),
              "exp": now + timedelta(minutes=5), "iss": JWT_ISSUER, "aud": JWT_AUDIENCE}
    alg = overrides.pop("_alg", "HS256")
    key = overrides.pop("_key", "test-secret-key-for-pytest-only-000")
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm=alg)


@pytest.mark.parametrize("token_kw", [
    {"aud": "someone-else"}, {"iss": "other-issuer"}, {"jti": None}, {"exp": None}, {"nbf": None},
    {"exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, {"_alg": "HS512"}, {"_key": "a-different-secret-key-0123456789"},
])
def test_tokens_with_bad_claims_are_rejected(tmp_path, token_kw):
    with _app(tmp_path) as c:
        assert c.get("/api/auth/me", headers={"Authorization": f"Bearer {_forge()}"}).status_code == 200
        r = c.get("/api/auth/me", headers={"Authorization": f"Bearer {_forge(**token_kw)}"})
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


def test_issued_tokens_carry_all_claims(tmp_path):
    with _app(tmp_path, access_token_expire_minutes=30) as c:
        tok = _login(c, "admin", "test-admin-pass").json()["access_token"]
        claims = jwt.get_unverified_claims(tok)
        assert {"sub", "jti", "iat", "nbf", "exp", "iss", "aud"} <= set(claims)
        assert claims["exp"] - claims["iat"] == 30 * 60


# ---------------------------------------------------------------- persistence
PHASE5_SCHEMA = """
CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  email TEXT UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user', created_at TEXT NOT NULL);
CREATE TABLE revoked_tokens (jti TEXT PRIMARY KEY, expires_at INTEGER NOT NULL);
CREATE TABLE jobs (id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL,
  request_json TEXT NOT NULL, result_json TEXT, error TEXT, cancel_requested INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def test_existing_phase5_database_is_migrated_in_place(tmp_path):
    from services.auth_service import hash_password
    db = tmp_path / "graphiq.db"
    con = sqlite3.connect(db)
    con.executescript(PHASE5_SCHEMA)
    con.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                ("ivy", "ivy@example.org", hash_password("ivy-pass-1"), "user", "2026-01-01T00:00:00+00:00"))
    con.commit()
    con.close()
    with _app(tmp_path) as c:
        assert _login(c, "ivy", "ivy-pass-1").status_code == 200
        from database.user_repository import SCHEMA_VERSION
        assert c.app.state.graphiq.users.schema_version() == SCHEMA_VERSION == 3
    con = sqlite3.connect(db)
    cols = {r[1] for r in con.execute("PRAGMA table_info(users)")}
    assert {"disabled", "password_changed_at"} <= cols
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"campaigns", "campaign_runs"} <= tables                      # Phase 10 migration applied too
    assert {"campaign_id", "worker_id", "retry_of", "attempt"} <= {r[1] for r in con.execute("PRAGMA table_info(jobs)")}


def test_concurrent_registration_is_safe(tmp_path):
    from database import DuplicateUserError, UserRepository
    path = str(tmp_path / "c.db")
    repos = [UserRepository(path) for _ in range(4)]  # like four workers
    for r in repos:
        r.initialise()
    errors, dupes = [], []

    def work(i):
        try:
            repos[i % 4].create_user(f"user{i}", "$2b$12$" + "x" * 53, f"user{i}@example.org")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)
        try:
            repos[i % 4].create_user("same", "$2b$12$" + "x" * 53, "same@example.org")
        except DuplicateUserError:
            dupes.append(i)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert repos[0].count_users() == 41 and len(dupes) == 39


def test_users_survive_restart_with_same_database(tmp_path):
    with _app(tmp_path) as c:
        assert _register(c, "jack").status_code == 201
    with _app(tmp_path) as c:
        assert _login(c, "jack", "s3cret-pass").status_code == 200


# ---------------------------------------------------------------- Redis
def test_spread_cache_ttl_is_bounded_and_namespaced():
    from graphiq_engine.cache import MAX_TTL, MIN_TTL, SpreadCache

    class Rec:
        def __init__(self):
            self.calls = []

        def setex(self, k, ttl, v):
            self.calls.append((k, ttl))

        def get(self, k):
            return None

    r = Rec()
    SpreadCache(r, 0, namespace="tenant-a").set("graphiq:spread:x", {"a": 1})
    SpreadCache(r, 10 ** 9).set("graphiq:spread:y", {"a": 1})
    assert r.calls == [("tenant-a:graphiq:spread:x", MIN_TTL), ("graphiq:spread:y", MAX_TTL)]


def test_cache_keys_change_with_dataset_and_model(app_state):
    eng = app_state.engine
    k1 = eng.cache_key(["user_1"], 100, 1, "m")
    old = eng.dataset_hash
    try:
        eng.dataset_hash = "different-dataset"
        assert eng.cache_key(["user_1"], 100, 1, "m") != k1
    finally:
        eng.dataset_hash = old


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.mark.skipif(shutil.which("redis-server") is None, reason="redis-server not installed")
def test_redis_with_password_and_wrong_password(tmp_path):
    from utils.cache import connect_redis
    port = _free_port()
    proc = subprocess.Popen(["redis-server", "--port", str(port), "--requirepass", "pw-for-test-only-123",
                             "--save", "", "--appendonly", "no"], stdout=subprocess.DEVNULL)
    try:
        time.sleep(0.5)
        good = Settings(secret_key=GOOD_KEY, redis_host="127.0.0.1", redis_port=port, redis_password="pw-for-test-only-123")
        bad = Settings(secret_key=GOOD_KEY, redis_host="127.0.0.1", redis_port=port, redis_password="wrong")
        url = Settings(secret_key=GOOD_KEY, redis_url=f"redis://:pw-for-test-only-123@127.0.0.1:{port}/1")
        assert connect_redis(good) is not None
        assert connect_redis(url) is not None
        assert connect_redis(bad) is None  # wrong credentials: run without cache, no crash
    finally:
        proc.terminate()
        proc.wait()


def test_unreachable_redis_times_out_quickly():
    from utils.cache import connect_redis
    t = time.time()
    assert connect_redis(Settings(secret_key=GOOD_KEY, redis_host="10.255.255.1", redis_port=6379, redis_timeout_s=0.3)) is None
    assert time.time() - t < 3


# ---------------------------------------------------------------- workers share deterministic state
def test_workers_compute_identical_state(client, api_settings):
    from main import create_app
    first = client.get("/ready").json()
    with TestClient(create_app(api_settings)) as other:
        second = other.get("/ready").json()
    assert first["state_digest"] and first["state_digest"] == second["state_digest"]
    from database.user_repository import SCHEMA_VERSION
    assert first["user_store_schema"] == SCHEMA_VERSION and isinstance(first["worker_pid"], int)
    assert second["graph_metrics"] in ("cache", "computed", "computed-uncached")


def test_validation_errors_never_echo_submitted_values(client):
    secret = "Hunter2026Hunter"
    for body in ({"username": "hunter", "email": "h@example.com", "password": secret + "hunter"},
                 {"username": "x", "email": "h@example.com", "password": secret},
                 {"username": "valid_name", "email": "not-an-email", "password": secret}):
        r = client.post("/api/auth/register", json=body)
        assert r.status_code == 422
        assert secret not in r.text
        for err in r.json()["detail"]:
            assert set(err) == {"loc", "msg", "type"}
