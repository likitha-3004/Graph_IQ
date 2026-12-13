"""Durable user store: snapshot to Redis, restore after a wiped disk, never overwrite
the saved copy after a failed restore (fake byte-level Redis, no server needed)."""
from __future__ import annotations

import os
import threading
import time
import zlib

import pytest

from database import UserRepository
from database.snapshot import UserStoreSnapshot


class FakeBytesRedis:
    def __init__(self):
        self.d, self.lock, self.down = {}, threading.Lock(), False

    def _check(self):
        if self.down:
            raise ConnectionError("redis down")

    def ping(self):
        self._check()
        return True

    def get(self, k):
        self._check()
        with self.lock:
            return self.d.get(k)

    def set(self, k, v):
        self._check()
        with self.lock:
            self.d[k] = v if isinstance(v, bytes) else str(v).encode()

    def pipeline(self, transaction=True):
        parent, ops = self, []

        class P:
            def set(self, k, v):
                ops.append((k, v))
                return self

            def execute(self):
                parent._check()
                for k, v in ops:
                    parent.set(k, v)
                return [True] * len(ops)

        return P()

    def close(self):
        pass


URL = "rediss://default:secret@example.upstash.io:6379"


def snap(path, client, **kw):
    return UserStoreSnapshot(URL, path, client=client, **kw)


def make_db(path, users=("alice",)):
    repo = UserRepository(str(path))
    repo.initialise()
    for u in users:
        repo.create_user(u, "$2b$12$hash-" + u, email=f"{u}@example.org")
    return repo


def test_first_start_uploads_and_restart_restores(tmp_path):
    r = FakeBytesRedis()
    db1 = tmp_path / "host1" / "graphiq.db"
    s1 = snap(db1, r)
    assert s1.restore() == "none"
    make_db(db1, ["alice", "bob"])
    s1.start()
    s1.stop()                                    # graceful shutdown -> final snapshot
    assert r.get("graphiq:userstore:v1:data") is not None and s1.uploads >= 1

    db2 = tmp_path / "host2" / "graphiq.db"      # a restart on a wiped disk
    s2 = snap(db2, r)
    assert s2.restore() == "restored"
    repo = UserRepository(str(db2))
    repo.initialise()
    assert repo.get_user("alice") is not None and repo.get_user("bob") is not None


def test_changes_are_uploaded_by_the_background_loop(tmp_path):
    r = FakeBytesRedis()
    db = tmp_path / "graphiq.db"
    s = snap(db, r, interval_s=1)
    s.restore()
    repo = make_db(db, ["alice"])
    s.start()
    n = s.uploads
    repo.create_user("carol", "$2b$12$hash-carol")
    deadline = time.time() + 5
    while s.uploads == n and time.time() < deadline:
        time.sleep(0.1)
    s.stop()
    assert s.uploads > n
    data = zlib.decompress(r.get("graphiq:userstore:v1:data"))
    restored = tmp_path / "check.db"
    restored.write_bytes(data)
    assert UserRepository(str(restored)).get_user("carol") is not None


def test_unchanged_content_is_not_reuploaded(tmp_path):
    r = FakeBytesRedis()
    db = tmp_path / "graphiq.db"
    s = snap(db, r)
    s.restore()
    make_db(db)
    assert s.snapshot() is True
    assert s.snapshot() is False and s.uploads == 1


def test_local_file_is_never_overwritten(tmp_path):
    r = FakeBytesRedis()
    other = tmp_path / "other.db"
    s0 = snap(other, r)
    s0.restore()
    make_db(other, ["remote_user"])
    s0.snapshot()
    db = tmp_path / "graphiq.db"
    make_db(db, ["local_user"])
    s = snap(db, r)
    assert s.restore() == "local-kept"
    repo = UserRepository(str(db))
    assert repo.get_user("local_user") is not None and repo.get_user("remote_user") is None


def test_unreachable_store_at_startup_never_overwrites_the_saved_copy(tmp_path):
    r = FakeBytesRedis()
    seed = tmp_path / "seed.db"
    s0 = snap(seed, r)
    s0.restore()
    make_db(seed, ["alice"])
    s0.snapshot()
    saved = r.get("graphiq:userstore:v1:data")

    r.down = True
    db = tmp_path / "fresh" / "graphiq.db"
    s = snap(db, r)
    assert s.restore() == "error" and s.uploads_enabled is False
    make_db(db, [])                      # app starts with an empty store
    r.down = False
    s.start()
    assert s.snapshot() is False
    s.stop()
    assert r.get("graphiq:userstore:v1:data") == saved   # untouched


def test_corrupt_snapshot_is_not_restored_and_not_overwritten(tmp_path):
    r = FakeBytesRedis()
    r.set("graphiq:userstore:v1:data", zlib.compress(b"not a sqlite database"))
    r.set("graphiq:userstore:v1:meta", "{}")
    db = tmp_path / "graphiq.db"
    s = snap(db, r)
    assert s.restore() == "error" and not os.path.exists(db)
    make_db(db)
    assert s.snapshot() is False
    assert zlib.decompress(r.get("graphiq:userstore:v1:data")) == b"not a sqlite database"


def test_checksum_mismatch_is_rejected(tmp_path):
    r = FakeBytesRedis()
    seed = tmp_path / "seed.db"
    s0 = snap(seed, r)
    s0.restore()
    make_db(seed)
    s0.snapshot()
    r.set("graphiq:userstore:v1:meta", '{"sha256": "0000"}')
    s = snap(tmp_path / "x.db", r)
    assert s.restore() == "error"


def test_credentials_never_in_stats(tmp_path):
    s = snap(tmp_path / "graphiq.db", FakeBytesRedis())
    s.restore()
    assert "secret" not in str(s.stats()) and s.stats()["target"] == "rediss://example.upstash.io:6379"


def test_settings_validation():
    from config import ConfigError, Settings

    base = dict(secret_key="x" * 40)
    Settings(**base, user_store_redis_url="rediss://u:p@h:6379").validate()
    with pytest.raises(ConfigError):
        Settings(**base, user_store_redis_url="http://h").validate()
    with pytest.raises(ConfigError):
        Settings(**base, user_store_snapshot_interval_s=0.5).validate()
