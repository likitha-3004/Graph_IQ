"""
Redis connection factory. Redis is optional: if it is disabled or
unreachable, the API runs without a cache (graphiq_engine.SpreadCache also
tolerates Redis failing later).

Credentials come only from the environment (REDIS_URL, or REDIS_HOST/PORT/
DB/USERNAME/PASSWORD/SSL). Connect and socket timeouts are bounded so a slow
or missing Redis cannot stall startup or requests. Cache keys are versioned
by the engine version, dataset fingerprint, probability-model hash, method,
simulation count and seed (see graphiq_engine.SpreadEngine.cache_key), and
every entry has a bounded TTL (SPREAD_CACHE_TTL, 60 s to 7 days).
"""
from __future__ import annotations

from typing import Optional

from .logging import get_logger

log = get_logger("cache")


def _describe(settings) -> str:
    """Connection target for logs, never including credentials."""
    if settings.redis_url:
        from urllib.parse import urlparse
        u = urlparse(settings.redis_url)
        return f"{u.scheme}://{u.hostname}:{u.port or 6379}{u.path or ''}"
    return f"{'rediss' if settings.redis_ssl else 'redis'}://{settings.redis_host}:{settings.redis_port}/{settings.redis_db}"


def connect_redis(settings):
    if not settings.redis_enabled:
        log.info("Redis disabled by configuration; running without a cache.")
        return None
    try:
        import redis

        common = dict(decode_responses=True, socket_connect_timeout=settings.redis_timeout_s,
                      socket_timeout=settings.redis_timeout_s, health_check_interval=30, retry_on_timeout=False)
        if settings.redis_url:
            client = redis.Redis.from_url(settings.redis_url, **common)
        else:
            client = redis.Redis(host=settings.redis_host, port=settings.redis_port, db=settings.redis_db,
                                 username=settings.redis_username or None, password=settings.redis_password or None,
                                 ssl=settings.redis_ssl, **common)
        client.ping()
        log.info("Redis connected at %s.", _describe(settings))
        return client
    except Exception as exc:  # noqa: BLE001 - any connection or auth problem
        log.warning("Redis not available at %s (%s); running without a cache.", _describe(settings), type(exc).__name__)
        return None


def close_redis(client) -> None:
    if client is None:
        return
    try:
        client.close()
    except Exception:  # noqa: BLE001
        pass


def redis_alive(client) -> Optional[bool]:
    if client is None:
        return None
    try:
        return bool(client.ping())
    except Exception:  # noqa: BLE001
        return False
