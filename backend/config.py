"""
Application settings, read once from the environment (and backend/.env).
Every tunable used by the API lives here; nothing else reads os.environ.

Secrets have no defaults. Settings.validate() refuses to start the API when
SECRET_KEY is missing, too short or a placeholder, when CORS would combine a
wildcard origin with credentials, or when an admin password is configured but
too weak for bcrypt. Error messages name the variable, never its value.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urlparse

from dotenv import load_dotenv

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
API_VERSION = "6.3.0"

# Input limits (documented in docs/API.md)
MAX_BUDGET_INR = 100_000_000.0  # INR 10 crore, above the cost of every creator combined
MIN_SIMULATIONS = 10
MAX_SIMULATIONS = 500
MAX_SAMPLE_SIZE = 100
MAX_RESULT_LIMIT = 400
MAX_KEYWORDS = 20

# Security limits
MIN_SECRET_KEY_LENGTH = 32
BCRYPT_MAX_BYTES = 72
MIN_ADMIN_PASSWORD_LENGTH = 12
MAX_TOKEN_MINUTES = 24 * 60
MIN_CACHE_TTL = 60
MAX_CACHE_TTL = 7 * 24 * 3600
ALLOWED_JWT_ALGORITHMS = ("HS256", "HS384", "HS512")
JWT_ISSUER = "graphiq-api"
JWT_AUDIENCE = "graphiq-dashboard"
DEV_CORS_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]
_PLACEHOLDER_MARKERS = ("change_me", "changeme", "replace_with", "your_secret", "secret_key_here", "<", "example")


class ConfigError(RuntimeError):
    """The environment does not describe a safe, runnable configuration."""


def _bool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, raw: Optional[str], default: int) -> int:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc


@dataclass
class Settings:
    # ── security (no defaults for secrets) ─────────────────────────────────
    secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    admin_username: str = ""  # admin is bootstrapped only when both are set
    admin_password: str = ""
    environment: str = "development"  # development | production
    cors_origins: List[str] = field(default_factory=list)  # empty -> DEV_CORS_ORIGINS in development
    # ── data ───────────────────────────────────────────────────────────────
    data_dir: str = BACKEND_DIR
    strict_data_validation: bool = True
    user_db_path: str = os.path.join(BACKEND_DIR, "data", "graphiq.db")
    legacy_users_file: str = ""  # import users.json only on explicit request (scripts/manage_users.py)
    # ── Redis (optional cache) ─────────────────────────────────────────────
    redis_enabled: bool = True
    redis_url: str = ""  # redis[s]://[user:password@]host:port/db; overrides host/port/password
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_username: str = ""
    redis_password: str = ""
    redis_ssl: bool = False
    redis_timeout_s: float = 1.0
    redis_key_prefix: str = "graphiq"
    spread_cache_ttl: int = 3600
    # Optimizer/comparison results (deterministic per input; keys are versioned by
    # dataset, probability model, engine and code, so the TTL only bounds memory).
    optimizer_cache_ttl: int = 900
    cache_lock_ttl_s: int = 300  # single-flight lock lifetime (expires if its owner dies)
    cache_lock_wait_s: float = 120.0  # how long an identical request waits for the owner
    # Durable copy of the SQLite user store in a persistent Redis (e.g. Upstash) for hosts
    # whose disk is wiped on restart. Empty = disabled. See database/snapshot.py.
    user_store_redis_url: str = ""
    user_store_snapshot_interval_s: float = 5.0
    # ── computation ────────────────────────────────────────────────────────
    spread_opt_simulations: int = 200
    spread_opt_seed: int = 101
    spread_eval_simulations: int = 1000
    spread_eval_seed: int = 2026
    louvain_seed: int = 42
    louvain_resolution: float = 1.0
    pagerank_alpha: float = 0.85
    analytics_betweenness_k: int = 200
    job_workers: int = 2
    # Graph metrics cache shared by workers and restarts (keyed by dataset + config).
    metrics_cache_enabled: bool = True
    metrics_cache_dir: str = ""  # empty -> <directory of USER_DB_PATH>/cache
    # Synchronous optimizations running at once per worker; more wait, then get 503.
    max_concurrent_optimizations: int = 2
    optimization_queue_timeout_s: float = 15.0
    log_level: str = "INFO"
    nlp_vocabulary_path: str = ""  # empty -> graphiq_nlp/vocabulary.json

    # ------------------------------------------------------------------ derived
    @property
    def effective_metrics_cache_dir(self) -> str:
        return self.metrics_cache_dir or os.path.join(os.path.dirname(os.path.abspath(self.user_db_path)), "cache")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def admin_configured(self) -> bool:
        return bool(self.admin_username and self.admin_password)

    def effective_cors_origins(self) -> List[str]:
        if self.cors_origins:
            return list(self.cors_origins)
        return [] if self.is_production else list(DEV_CORS_ORIGINS)

    # ------------------------------------------------------------------ validation
    def validate(self) -> "Settings":
        problems: List[str] = []
        key = self.secret_key or ""
        if not key:
            problems.append("SECRET_KEY is not set (generate one: python -c \"import secrets; print(secrets.token_urlsafe(48))\")")
        elif len(key) < MIN_SECRET_KEY_LENGTH:
            problems.append(f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters")
        elif any(m in key.lower() for m in _PLACEHOLDER_MARKERS):
            problems.append("SECRET_KEY still contains a placeholder value")
        if self.jwt_algorithm not in ALLOWED_JWT_ALGORITHMS:
            problems.append(f"ALGORITHM must be one of {', '.join(ALLOWED_JWT_ALGORITHMS)}")
        if not 5 <= self.access_token_expire_minutes <= MAX_TOKEN_MINUTES:
            problems.append(f"ACCESS_TOKEN_EXPIRE_MINUTES must be between 5 and {MAX_TOKEN_MINUTES}")
        if self.environment not in ("development", "production"):
            problems.append("ENVIRONMENT must be 'development' or 'production'")
        if bool(self.admin_username) != bool(self.admin_password):
            problems.append("set both ADMIN_USERNAME and ADMIN_PASSWORD, or neither")
        if self.admin_password:
            n = len(self.admin_password.encode("utf-8"))
            if len(self.admin_password) < MIN_ADMIN_PASSWORD_LENGTH:
                problems.append(f"ADMIN_PASSWORD must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters")
            if n > BCRYPT_MAX_BYTES:
                problems.append(f"ADMIN_PASSWORD must be at most {BCRYPT_MAX_BYTES} bytes in UTF-8 (bcrypt limit)")
            if any(m in self.admin_password.lower() for m in _PLACEHOLDER_MARKERS):
                problems.append("ADMIN_PASSWORD still contains a placeholder value")
        origins = self.effective_cors_origins()
        if "*" in origins:
            problems.append("CORS_ORIGINS must list explicit origins; '*' is not allowed with credentials")
        for o in origins:
            if o == "*":
                continue
            u = urlparse(o)
            if u.scheme not in ("http", "https") or not u.netloc or u.path not in ("", "/"):
                problems.append(f"CORS origin {o!r} must look like https://host[:port]")
            elif self.is_production and u.scheme != "https" and u.hostname not in ("localhost", "127.0.0.1"):
                problems.append(f"CORS origin {o!r} must use https in production")
        if self.is_production and not origins:
            problems.append("CORS_ORIGINS must be set in production")
        if not MIN_CACHE_TTL <= self.spread_cache_ttl <= MAX_CACHE_TTL:
            problems.append(f"SPREAD_CACHE_TTL must be between {MIN_CACHE_TTL} and {MAX_CACHE_TTL} seconds")
        if not MIN_CACHE_TTL <= self.optimizer_cache_ttl <= MAX_CACHE_TTL:
            problems.append(f"OPTIMIZER_CACHE_TTL must be between {MIN_CACHE_TTL} and {MAX_CACHE_TTL} seconds")
        if not 5 <= self.cache_lock_ttl_s <= 3600:
            problems.append("CACHE_LOCK_TTL_S must be between 5 and 3600")
        if not 0 <= self.cache_lock_wait_s <= 3600:
            problems.append("CACHE_LOCK_WAIT_S must be between 0 and 3600")
        if self.user_store_redis_url and urlparse(self.user_store_redis_url).scheme not in ("redis", "rediss"):
            problems.append("USER_STORE_REDIS_URL must start with redis:// or rediss://")
        if not 1 <= self.user_store_snapshot_interval_s <= 300:
            problems.append("USER_STORE_SNAPSHOT_INTERVAL_S must be between 1 and 300")
        if not 0.1 <= self.redis_timeout_s <= 10:
            problems.append("REDIS_TIMEOUT_S must be between 0.1 and 10")
        if not 1 <= self.job_workers <= 16:
            problems.append("JOB_WORKERS must be between 1 and 16")
        if not 1 <= self.max_concurrent_optimizations <= 32:
            problems.append("MAX_CONCURRENT_OPTIMIZATIONS must be between 1 and 32")
        if not 0 < self.optimization_queue_timeout_s <= 600:
            problems.append("OPTIMIZATION_QUEUE_TIMEOUT_S must be in (0, 600]")
        if problems:
            raise ConfigError("Invalid configuration:\n  - " + "\n  - ".join(problems))
        return self

    # ------------------------------------------------------------------ loading
    @classmethod
    def from_env(cls, load_dotenv_file: bool = True) -> "Settings":
        if load_dotenv_file:
            load_dotenv(os.path.join(BACKEND_DIR, ".env"))
        e = os.environ.get
        d = cls()
        return cls(
            secret_key=e("SECRET_KEY", ""),
            jwt_algorithm=e("ALGORITHM", d.jwt_algorithm),
            access_token_expire_minutes=_int("ACCESS_TOKEN_EXPIRE_MINUTES", e("ACCESS_TOKEN_EXPIRE_MINUTES"), d.access_token_expire_minutes),
            admin_username=e("ADMIN_USERNAME", ""),
            admin_password=e("ADMIN_PASSWORD", ""),
            environment=e("ENVIRONMENT", d.environment).strip().lower(),
            cors_origins=[o.strip().rstrip("/") for o in e("CORS_ORIGINS", "").split(",") if o.strip()],
            data_dir=e("GRAPHIQ_DATA_DIR", d.data_dir),
            strict_data_validation=_bool(e("STRICT_DATA_VALIDATION", "true")),
            user_db_path=e("USER_DB_PATH", d.user_db_path),
            legacy_users_file=e("LEGACY_USERS_FILE", ""),
            redis_enabled=_bool(e("REDIS_ENABLED", "true")),
            redis_url=e("REDIS_URL", ""),
            redis_host=e("REDIS_HOST", d.redis_host),
            redis_port=_int("REDIS_PORT", e("REDIS_PORT"), d.redis_port),
            redis_db=_int("REDIS_DB", e("REDIS_DB"), d.redis_db),
            redis_username=e("REDIS_USERNAME", ""),
            redis_password=e("REDIS_PASSWORD", ""),
            redis_ssl=_bool(e("REDIS_SSL", "false")),
            redis_timeout_s=float(e("REDIS_TIMEOUT_S", d.redis_timeout_s)),
            redis_key_prefix=e("REDIS_KEY_PREFIX", d.redis_key_prefix),
            spread_cache_ttl=_int("SPREAD_CACHE_TTL", e("SPREAD_CACHE_TTL"), d.spread_cache_ttl),
            optimizer_cache_ttl=_int("OPTIMIZER_CACHE_TTL", e("OPTIMIZER_CACHE_TTL"), d.optimizer_cache_ttl),
            cache_lock_ttl_s=_int("CACHE_LOCK_TTL_S", e("CACHE_LOCK_TTL_S"), d.cache_lock_ttl_s),
            cache_lock_wait_s=float(e("CACHE_LOCK_WAIT_S", d.cache_lock_wait_s)),
            user_store_redis_url=e("USER_STORE_REDIS_URL", "").strip(),
            user_store_snapshot_interval_s=float(e("USER_STORE_SNAPSHOT_INTERVAL_S", d.user_store_snapshot_interval_s)),
            spread_opt_simulations=_int("SPREAD_OPT_SIMULATIONS", e("SPREAD_OPT_SIMULATIONS"), d.spread_opt_simulations),
            spread_opt_seed=_int("SPREAD_OPT_SEED", e("SPREAD_OPT_SEED"), d.spread_opt_seed),
            spread_eval_simulations=_int("SPREAD_EVAL_SIMULATIONS", e("SPREAD_EVAL_SIMULATIONS"), d.spread_eval_simulations),
            spread_eval_seed=_int("SPREAD_EVAL_SEED", e("SPREAD_EVAL_SEED"), d.spread_eval_seed),
            louvain_seed=_int("LOUVAIN_SEED", e("LOUVAIN_SEED"), d.louvain_seed),
            louvain_resolution=float(e("LOUVAIN_RESOLUTION", d.louvain_resolution)),
            pagerank_alpha=float(e("PAGERANK_ALPHA", d.pagerank_alpha)),
            analytics_betweenness_k=_int("ANALYTICS_BETWEENNESS_K", e("ANALYTICS_BETWEENNESS_K"), d.analytics_betweenness_k),
            job_workers=_int("JOB_WORKERS", e("JOB_WORKERS"), d.job_workers),
            metrics_cache_enabled=_bool(e("METRICS_CACHE_ENABLED", "true")),
            metrics_cache_dir=e("METRICS_CACHE_DIR", ""),
            max_concurrent_optimizations=_int("MAX_CONCURRENT_OPTIMIZATIONS", e("MAX_CONCURRENT_OPTIMIZATIONS"),
                                              d.max_concurrent_optimizations),
            optimization_queue_timeout_s=float(e("OPTIMIZATION_QUEUE_TIMEOUT_S", d.optimization_queue_timeout_s)),
            log_level=e("LOG_LEVEL", d.log_level),
            nlp_vocabulary_path=e("NLP_VOCABULARY_PATH", d.nlp_vocabulary_path),
        )
