"""
SQLite persistence for users, revoked tokens and background jobs.

* One database file shared by every Uvicorn worker (WAL journal, 5 s busy
  timeout, one short-lived connection per operation), so a user registered
  through one worker can log in through any other, and job state is visible
  to all workers.
* Usernames and e-mail addresses are unique, case-insensitively.
* Only bcrypt hashes are stored.
* Schema changes are numbered migrations tracked in PRAGMA user_version;
  initialise() applies the missing ones in order inside a transaction, so an
  existing database is upgraded in place and users are never lost.
* users.json from the first prototype can be imported once with
  scripts/manage_users.py import-legacy (never automatically).
"""
from __future__ import annotations

import json
import os
import socket
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email TEXT UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    owner TEXT NOT NULL,
    request_json TEXT NOT NULL,
    result_json TEXT,
    error TEXT,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


# Ordered migrations: index i upgrades user_version i -> i + 1. Never edit a released step.
MIGRATIONS = [
    # 0 -> 1: the Phase 5 schema
    SCHEMA,
    # 1 -> 2: account disabling, password-change timestamp, indexes for expiry clean-up and job lookups
    """
    ALTER TABLE users ADD COLUMN disabled INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE users ADD COLUMN password_changed_at TEXT;
    CREATE INDEX IF NOT EXISTS idx_revoked_expires ON revoked_tokens (expires_at);
    CREATE INDEX IF NOT EXISTS idx_jobs_owner ON jobs (owner, created_at);
    """,
    # 2 -> 3 (Phase 10): campaigns owned by users, their run history, and job ownership details
    """
    CREATE TABLE IF NOT EXISTS campaigns (
        id TEXT PRIMARY KEY,
        owner TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT,
        budget REAL NOT NULL,
        config_json TEXT NOT NULL,
        portfolio_json TEXT,
        portfolio_run_id TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_campaigns_owner ON campaigns (owner, updated_at);
    CREATE TABLE IF NOT EXISTS campaign_runs (
        id TEXT PRIMARY KEY,
        campaign_id TEXT NOT NULL,
        owner TEXT NOT NULL,
        kind TEXT NOT NULL,
        algorithm TEXT,
        status TEXT NOT NULL,
        job_id TEXT,
        request_json TEXT NOT NULL,
        summary_json TEXT,
        result_json TEXT,
        error TEXT,
        created_at TEXT NOT NULL,
        finished_at TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_runs_campaign ON campaign_runs (campaign_id, created_at);
    CREATE INDEX IF NOT EXISTS idx_runs_job ON campaign_runs (job_id);
    ALTER TABLE jobs ADD COLUMN campaign_id TEXT;
    ALTER TABLE jobs ADD COLUMN worker_id TEXT;
    ALTER TABLE jobs ADD COLUMN retry_of TEXT;
    ALTER TABLE jobs ADD COLUMN attempt INTEGER NOT NULL DEFAULT 1
    """,
]
SCHEMA_VERSION = len(MIGRATIONS)


class UserStoreError(RuntimeError):
    """The user database cannot be read or written."""


class DuplicateUserError(ValueError):
    pass


def _proc_start(pid) -> str:
    """Kernel start time of a process (Linux /proc), '' where unavailable. With the pid it
    identifies one process lifetime even after a container restart reuses the pid."""
    try:
        with open(f"/proc/{int(pid)}/stat", encoding="ascii") as f:
            return f.read().rsplit(")", 1)[1].split()[19]
    except (OSError, ValueError, IndexError):
        return ""


def worker_id() -> str:
    """host:pid:start of the process that owns a job (detects jobs orphaned by a dead worker)."""
    return f"{socket.gethostname()}:{os.getpid()}:{_proc_start(os.getpid())}"


def _owner_alive(wid: str) -> bool:
    """True if the worker process that created the job is still the same running process."""
    parts = (wid or "").split(":")
    if len(parts) < 2 or parts[0] != socket.gethostname():
        return len(parts) >= 2  # another host: cannot check, leave it alone
    pid, start = parts[1], (parts[2] if len(parts) > 2 else "")
    try:
        os.kill(int(pid), 0)
    except (ValueError, ProcessLookupError):
        return False
    except PermissionError:
        pass
    except OSError:
        return False
    return not start or _proc_start(pid) in ("", start)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class UserRepository:
    def __init__(self, path: str):
        self.path = path
        self._init_lock = threading.Lock()

    # ── connection ─────────────────────────────────────────────────────────
    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        try:
            conn = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        except sqlite3.Error as exc:
            raise UserStoreError(f"cannot open user database: {exc}") from exc
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout=5000")
            yield conn
        except sqlite3.IntegrityError:
            raise
        except sqlite3.Error as exc:
            raise UserStoreError(f"user database error: {exc}") from exc
        finally:
            conn.close()

    def initialise(self) -> None:
        with self._init_lock:
            d = os.path.dirname(self.path)
            try:
                if d:
                    os.makedirs(d, exist_ok=True)
            except OSError as exc:
                raise UserStoreError(f"cannot create {d}: {exc}") from exc
            with self._conn() as c:
                c.execute("PRAGMA journal_mode=WAL")
                self._migrate(c)

    def _migrate(self, c: sqlite3.Connection) -> None:
        """Apply pending migrations under an exclusive lock (safe when several workers start at once)."""
        c.execute("BEGIN IMMEDIATE")
        try:
            version = int(c.execute("PRAGMA user_version").fetchone()[0])
            if version == 0 and c.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone():
                version = 1  # a Phase 5 database created before versioning existed
            for i in range(version, SCHEMA_VERSION):
                for stmt in [x.strip() for x in MIGRATIONS[i].split(";") if x.strip()]:
                    c.execute(stmt)
            c.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise

    def schema_version(self) -> int:
        with self._conn() as c:
            return int(c.execute("PRAGMA user_version").fetchone()[0])

    def ping(self) -> bool:
        try:
            with self._conn() as c:
                c.execute("SELECT 1 FROM users LIMIT 1")
            return True
        except UserStoreError:
            return False

    # ── users ──────────────────────────────────────────────────────────────
    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        with self._conn() as c:
            row = c.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None

    def create_user(self, username: str, password_hash: str, email: Optional[str] = None,
                    role: str = "user") -> Dict[str, Any]:
        try:
            with self._conn() as c:
                c.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                          (username, email, password_hash, role, _now()))
        except sqlite3.IntegrityError as exc:
            field = "email" if "email" in str(exc) else "username"
            raise DuplicateUserError(field) from exc
        return self.get_user(username)

    def upsert_admin(self, username: str, password_hash: str) -> None:
        """Admin credentials come from the environment and are authoritative."""
        with self._conn() as c:
            c.execute("""INSERT INTO users (username, password_hash, role, created_at, password_changed_at)
                         VALUES (?, ?, 'admin', ?, ?)
                         ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash, role = 'admin',
                         disabled = 0, password_changed_at = excluded.password_changed_at""",
                      (username, password_hash, _now(), _now()))

    def list_users(self) -> List[Dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute("SELECT username, email, role, disabled, created_at FROM users ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def set_disabled(self, username: str, disabled: bool) -> bool:
        with self._conn() as c:
            cur = c.execute("UPDATE users SET disabled = ? WHERE username = ?", (1 if disabled else 0, username))
        return cur.rowcount > 0

    def set_password(self, username: str, password_hash: str) -> bool:
        with self._conn() as c:
            cur = c.execute("UPDATE users SET password_hash = ?, password_changed_at = ? WHERE username = ?",
                            (password_hash, _now(), username))
        return cur.rowcount > 0

    def set_role(self, username: str, role: str) -> bool:
        with self._conn() as c:
            cur = c.execute("UPDATE users SET role = ? WHERE username = ?", (role, username))
        return cur.rowcount > 0

    def count_users(self) -> int:
        with self._conn() as c:
            return int(c.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def migrate_legacy_users(self, legacy_file: str) -> int:
        """Import users.json once (bcrypt hashes copied, existing usernames kept)."""
        if not legacy_file or not os.path.exists(legacy_file):
            return 0
        with self._conn() as c:
            if c.execute("SELECT 1 FROM meta WHERE key = 'legacy_users_imported'").fetchone():
                return 0
        try:
            with open(legacy_file, "r", encoding="utf-8") as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return 0
        imported = 0
        with self._conn() as c:
            for uname, h in (saved or {}).items():
                if not uname or not isinstance(h, str) or not h.startswith("$2"):
                    continue
                cur = c.execute("INSERT OR IGNORE INTO users (username, password_hash, role, created_at) "
                                "VALUES (?, ?, 'user', ?)", (uname, h, _now()))
                imported += cur.rowcount
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('legacy_users_imported', ?)", (_now(),))
        return imported

    # ── token revocation ───────────────────────────────────────────────────
    def revoke_token(self, jti: str, expires_at: int) -> None:
        with self._conn() as c:
            c.execute("INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)", (jti, int(expires_at)))
            c.execute("DELETE FROM revoked_tokens WHERE expires_at < strftime('%s','now')")

    def is_revoked(self, jti: str) -> bool:
        with self._conn() as c:
            return c.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,)).fetchone() is not None

    # ── jobs ───────────────────────────────────────────────────────────────
    def create_job(self, job_id: str, kind: str, owner: str, request: dict, campaign_id: Optional[str] = None,
                   retry_of: Optional[str] = None, attempt: int = 1) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO jobs (id, kind, status, owner, request_json, created_at, campaign_id, worker_id, "
                      "retry_of, attempt) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (job_id, kind, "queued", owner, json.dumps(request), _now(), campaign_id, worker_id(),
                       retry_of, int(attempt)))

    def find_retry(self, job_id: str) -> Optional[Dict[str, Any]]:
        """A live (queued/running) or completed retry of job_id, so repeated retry calls are idempotent."""
        with self._conn() as c:
            row = c.execute("SELECT * FROM jobs WHERE retry_of = ? AND status IN ('queued','running','completed') "
                            "ORDER BY created_at DESC LIMIT 1", (job_id,)).fetchone()
        return dict(row) if row else None

    def update_job(self, job_id: str, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*fields.values(), job_id))

    def mark_job(self, job_id: str, status: str, result: Optional[dict] = None, error: Optional[str] = None) -> None:
        f: Dict[str, Any] = {"status": status}
        if status == "running":
            f["started_at"] = _now()
        if status in ("completed", "failed", "cancelled"):
            f["finished_at"] = _now()
        if result is not None:
            f["result_json"] = json.dumps(result)
        if error is not None:
            f["error"] = error
        self.update_job(job_id, **f)

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as c:
            row = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None

    def list_jobs(self, owner: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM jobs WHERE owner = ? ORDER BY created_at DESC LIMIT ?",
                             (owner, limit)).fetchall()
        return [dict(r) for r in rows]

    def fail_interrupted_jobs(self) -> int:
        """Fail jobs that can never finish: queued/running jobs whose owning worker process is
        gone. Jobs owned by a live worker on this host (another uvicorn worker) are left alone,
        so a respawned worker no longer fails its siblings' running jobs (Phase 10 fix)."""
        me = worker_id()
        with self._conn() as c:
            rows = c.execute("SELECT id, worker_id FROM jobs WHERE status IN ('queued', 'running')").fetchall()
            dead = [r["id"] for r in rows if r["worker_id"] != me and not _owner_alive(r["worker_id"] or "")]
            for jid in dead:
                c.execute("UPDATE jobs SET status = 'failed', error = 'interrupted: the worker running it stopped', "
                          "finished_at = ? WHERE id = ? AND status IN ('queued', 'running')", (_now(), jid))
                c.execute("UPDATE campaign_runs SET status = 'failed', error = 'interrupted: the worker running it "
                          "stopped', finished_at = ? WHERE job_id = ? AND status IN ('queued', 'running')", (_now(), jid))
            return len(dead)

    # ── campaigns ──────────────────────────────────────────────────────────
    def create_campaign(self, cid: str, owner: str, name: str, description: Optional[str], budget: float,
                        config: dict) -> Dict[str, Any]:
        now = _now()
        with self._conn() as c:
            c.execute("INSERT INTO campaigns (id, owner, name, description, budget, config_json, created_at, updated_at) "
                      "VALUES (?,?,?,?,?,?,?,?)", (cid, owner, name, description, float(budget), json.dumps(config), now, now))
        return self.get_campaign(cid, owner)

    def get_campaign(self, cid: str, owner: str) -> Optional[Dict[str, Any]]:
        """Only the owner's campaign: another user's id is indistinguishable from a missing one."""
        with self._conn() as c:
            row = c.execute("SELECT * FROM campaigns WHERE id = ? AND owner = ?", (cid, owner)).fetchone()
        return dict(row) if row else None

    def list_campaigns(self, owner: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute("SELECT c.*, (SELECT COUNT(*) FROM campaign_runs r WHERE r.campaign_id = c.id) AS run_count "
                             "FROM campaigns c WHERE owner = ? ORDER BY updated_at DESC LIMIT ?", (owner, limit)).fetchall()
        return [dict(r) for r in rows]

    def update_campaign(self, cid: str, owner: str, **fields) -> bool:
        allowed = {"name", "description", "budget", "config_json", "portfolio_json", "portfolio_run_id"}
        f = {k: v for k, v in fields.items() if k in allowed}
        if not f:
            return self.get_campaign(cid, owner) is not None
        f["updated_at"] = _now()
        cols = ", ".join(f"{k} = ?" for k in f)
        with self._conn() as c:
            cur = c.execute(f"UPDATE campaigns SET {cols} WHERE id = ? AND owner = ?", (*f.values(), cid, owner))
            return cur.rowcount == 1

    def delete_campaign(self, cid: str, owner: str) -> bool:
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            cur = c.execute("DELETE FROM campaigns WHERE id = ? AND owner = ?", (cid, owner))
            if cur.rowcount == 1:
                c.execute("DELETE FROM campaign_runs WHERE campaign_id = ? AND owner = ?", (cid, owner))
                c.execute("UPDATE jobs SET cancel_requested = 1 WHERE campaign_id = ? AND owner = ? "
                          "AND status IN ('queued','running')", (cid, owner))
            c.execute("COMMIT")
            return cur.rowcount == 1

    def add_run(self, rid: str, campaign_id: str, owner: str, kind: str, algorithm: Optional[str], status: str,
                request: dict, summary: Optional[dict] = None, result: Optional[dict] = None,
                error: Optional[str] = None, job_id: Optional[str] = None) -> None:
        finished = _now() if status in ("completed", "failed", "cancelled") else None
        with self._conn() as c:
            c.execute("INSERT INTO campaign_runs (id, campaign_id, owner, kind, algorithm, status, job_id, request_json, "
                      "summary_json, result_json, error, created_at, finished_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (rid, campaign_id, owner, kind, algorithm, status, job_id, json.dumps(request),
                       json.dumps(summary) if summary is not None else None,
                       json.dumps(result) if result is not None else None, error, _now(), finished))
            c.execute("UPDATE campaigns SET updated_at = ? WHERE id = ?", (_now(), campaign_id))

    def finish_run_for_job(self, job_id: str, status: str, summary: Optional[dict] = None,
                           result: Optional[dict] = None, error: Optional[str] = None) -> None:
        with self._conn() as c:
            c.execute("UPDATE campaign_runs SET status = ?, summary_json = COALESCE(?, summary_json), "
                      "result_json = COALESCE(?, result_json), error = ?, finished_at = ? WHERE job_id = ?",
                      (status, json.dumps(summary) if summary is not None else None,
                       json.dumps(result) if result is not None else None, error,
                       _now() if status in ("completed", "failed", "cancelled") else None, job_id))
            if status == "running":
                c.execute("UPDATE campaign_runs SET status = 'running' WHERE job_id = ?", (job_id,))

    def list_runs(self, campaign_id: str, owner: str, kind: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        q = "SELECT id, campaign_id, kind, algorithm, status, job_id, summary_json, error, created_at, finished_at " \
            "FROM campaign_runs WHERE campaign_id = ? AND owner = ?"
        args: list = [campaign_id, owner]
        if kind:
            q += " AND kind = ?"
            args.append(kind)
        q += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        args.append(limit)
        with self._conn() as c:
            return [dict(r) for r in c.execute(q, args).fetchall()]

    def get_run(self, rid: str, campaign_id: str, owner: str) -> Optional[Dict[str, Any]]:
        with self._conn() as c:
            row = c.execute("SELECT * FROM campaign_runs WHERE id = ? AND campaign_id = ? AND owner = ?",
                            (rid, campaign_id, owner)).fetchone()
        return dict(row) if row else None
