"""
Durable copy of the SQLite user store in Redis (for hosts without a persistent disk).

On hosts such as Render's free web services the local filesystem is discarded on
every restart, so the SQLite file holding users, revoked tokens, campaigns, runs
and jobs would start empty after each sleep or redeploy. When USER_STORE_REDIS_URL
points at a persistent Redis (for example Upstash), this module:

* restore(): at startup, before the store is opened, downloads the last snapshot
  if the local database file does not exist yet (a local file always wins, so a
  host with a real disk is never overwritten);
* start(): checks every USER_STORE_SNAPSHOT_INTERVAL_S seconds whether the
  database (or its WAL) changed and, if so, uploads a consistent snapshot taken
  with SQLite's online backup API;
* stop(): uploads a final snapshot on graceful shutdown (SIGTERM on redeploy/sleep).

Safety: if the snapshot cannot be read at startup (Redis unreachable or the data
corrupt), uploads are disabled for the life of the process, so an empty fresh
database can never overwrite the saved one. Snapshots are zlib-compressed and
checked with SHA-256 on restore. The URL is never logged (it carries a password).
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import time
import zlib
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

from utils.logging import get_logger

log = get_logger("user_store_backup")


def describe(url: str) -> str:
    """Redis target without credentials, for logs."""
    u = urlparse(url)
    return f"{u.scheme}://{u.hostname}:{u.port or 6379}"


class UserStoreSnapshot:
    def __init__(self, url: str, db_path: str, interval_s: float = 5.0, key_prefix: str = "graphiq",
                 timeout_s: float = 5.0, client=None):
        self.url = url
        self.db_path = os.path.abspath(db_path)
        self.interval_s = max(1.0, float(interval_s))
        base = f"{(key_prefix or 'graphiq').rstrip(':')}:userstore:v1"
        self.data_key, self.meta_key = base + ":data", base + ":meta"
        self.timeout_s = timeout_s
        self.client = client
        self.uploads_enabled = False
        self.restore_result: Optional[str] = None
        self.last_sha: Optional[str] = None
        self.last_saved_at: Optional[str] = None
        self.uploads = 0
        self.errors = 0
        self._fingerprint = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    # ── connection ────────────────────────────────────────────────────────
    def _connect(self):
        if self.client is None:
            import redis

            self.client = redis.Redis.from_url(self.url, decode_responses=False, socket_timeout=self.timeout_s,
                                               socket_connect_timeout=self.timeout_s, health_check_interval=30)
        return self.client

    # ── restore ──────────────────────────────────────────────────────────
    def restore(self) -> str:
        """'local-kept' | 'restored' | 'none' | 'error'. Call before opening the database."""
        if os.path.exists(self.db_path) and os.path.getsize(self.db_path) > 0:
            self.restore_result = "local-kept"
            self.uploads_enabled = True
            log.info("User store: local database kept (%s); snapshots go to %s.", self.db_path, describe(self.url))
            return self.restore_result
        try:
            c = self._connect()
            c.ping()
            meta_raw, blob = c.get(self.meta_key), c.get(self.data_key)
        except Exception as exc:  # noqa: BLE001 - any connection/auth error
            self.errors += 1
            self.restore_result = "error"
            log.error("User store: snapshot store %s unreachable (%s); starting with an empty database and "
                      "NOT uploading snapshots this run, so the saved copy is preserved.",
                      describe(self.url), type(exc).__name__)
            return self.restore_result
        if blob is None:
            self.restore_result = "none"
            self.uploads_enabled = True
            log.info("User store: no snapshot in %s yet; starting fresh.", describe(self.url))
            return self.restore_result
        try:
            meta = json.loads(meta_raw) if meta_raw else {}
            data = zlib.decompress(blob)
            sha = hashlib.sha256(data).hexdigest()
            if meta.get("sha256") and meta["sha256"] != sha:
                raise ValueError("checksum mismatch")
            os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
            for suffix in ("-wal", "-shm"):
                if os.path.exists(self.db_path + suffix):
                    os.remove(self.db_path + suffix)
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.db_path) or ".", suffix=".restore")
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, self.db_path)
            self._check_sqlite()
        except Exception as exc:  # noqa: BLE001 - corrupt snapshot: never overwrite it
            self.errors += 1
            self.restore_result = "error"
            if os.path.exists(self.db_path):
                os.remove(self.db_path)
            log.error("User store: snapshot could not be restored (%s); starting empty and NOT uploading "
                      "snapshots this run.", exc)
            return self.restore_result
        self.last_sha, self.last_saved_at = sha, meta.get("saved_at")
        self.uploads_enabled = True
        self.restore_result = "restored"
        log.info("User store: restored %d bytes saved at %s from %s.", len(data), meta.get("saved_at"),
                 describe(self.url))
        return self.restore_result

    def _check_sqlite(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                raise ValueError(f"integrity_check: {ok}")
        finally:
            conn.close()

    # ── snapshots ────────────────────────────────────────────────────────
    def _stat(self):
        out = []
        for p in (self.db_path, self.db_path + "-wal"):
            try:
                st = os.stat(p)
                out.append((st.st_mtime_ns, st.st_size))
            except FileNotFoundError:
                out.append(None)
        return tuple(out)

    def snapshot(self, force: bool = False) -> bool:
        """Upload a consistent copy if the content changed. Returns True if uploaded."""
        if not self.uploads_enabled or not os.path.exists(self.db_path):
            return False
        with self._lock:
            fd, tmp = tempfile.mkstemp(suffix=".snapshot")
            os.close(fd)
            try:
                src = sqlite3.connect(self.db_path, timeout=10)
                dst = sqlite3.connect(tmp)
                try:
                    src.backup(dst)  # consistent, includes committed WAL content
                finally:
                    dst.close()
                    src.close()
                with open(tmp, "rb") as f:
                    data = f.read()
            except Exception as exc:  # noqa: BLE001
                self.errors += 1
                log.warning("User store: snapshot failed (%s).", type(exc).__name__)
                return False
            finally:
                os.remove(tmp)
            sha = hashlib.sha256(data).hexdigest()
            if sha == self.last_sha and not force:
                return False
            saved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            meta = json.dumps({"sha256": sha, "size": len(data), "saved_at": saved_at, "format": "sqlite+zlib"})
            try:
                pipe = self._connect().pipeline(transaction=True)
                pipe.set(self.data_key, zlib.compress(data, 6))
                pipe.set(self.meta_key, meta)
                pipe.execute()
            except Exception as exc:  # noqa: BLE001 - retried on the next change
                self.errors += 1
                log.warning("User store: snapshot upload to %s failed (%s); will retry.",
                            describe(self.url), type(exc).__name__)
                return False
            self.last_sha, self.last_saved_at = sha, saved_at
            self.uploads += 1
            log.info("User store: snapshot saved (%d bytes).", len(data))
            return True

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            fp = self._stat()
            if fp != self._fingerprint:
                if self.snapshot():
                    self._fingerprint = self._stat()
                elif self.last_sha is not None:
                    self._fingerprint = fp  # content unchanged (e.g. a checkpoint)

    def start(self) -> None:
        if not self.uploads_enabled or self._thread is not None:
            return
        self._fingerprint = self._stat()
        if self.restore_result in ("none", "local-kept"):
            self.snapshot()  # make sure a copy exists right away
            self._fingerprint = self._stat()
        self._thread = threading.Thread(target=self._loop, name="user-store-snapshot", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=self.interval_s + 5)
        self.snapshot()  # final copy on graceful shutdown
        try:
            if self.client is not None:
                self.client.close()
        except Exception:  # noqa: BLE001
            pass

    def stats(self) -> dict:
        return {"enabled": True, "target": describe(self.url), "restore": self.restore_result,
                "uploads_enabled": self.uploads_enabled, "uploads": self.uploads, "errors": self.errors,
                "last_saved_at": self.last_saved_at, "interval_s": self.interval_s}
