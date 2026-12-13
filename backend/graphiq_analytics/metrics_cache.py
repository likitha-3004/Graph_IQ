"""
On-disk cache of the expensive graph metrics (Phase 10).

Every uvicorn worker used to compute betweenness, closeness, PageRank, Louvain
and the singleton spreads itself at startup (~7.5 s on 4,500 nodes, ~105 s on
20,000). The results are deterministic functions of the dataset and the
configuration, so the first worker computes them once and every other worker,
and every restart on the same dataset, loads them.

Key: sha256 over the dataset fingerprint, the analytics config hash, the
spread-engine version, the probability-model hash, the optimizer world
parameters and CACHE_FORMAT. Any change to the data or to a parameter gives a
different key, so a stale file can never be read; invalidation is by
construction. Old keys are pruned (the newest KEEP files stay).

Concurrency: an exclusive lock file (O_CREAT | O_EXCL, portable to Windows)
makes exactly one process compute; the others wait for the file to appear.
A lock older than STALE_LOCK_S (a crashed worker) is taken over. Writes go to
a temporary file and are renamed into place, so a reader never sees a partial
file. Any read problem (corrupt, wrong key, wrong node set) means "compute".
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Callable, Optional, Tuple

CACHE_FORMAT = "graphiq-metrics-v1"
KEEP = 3
STALE_LOCK_S = 900.0
WAIT_S = 600.0


def cache_key(dataset_fingerprint: str, analytics_config_hash: str, engine_version: str, model_hash: str,
              opt_simulations: int, opt_seed: int) -> str:
    blob = json.dumps([CACHE_FORMAT, dataset_fingerprint, analytics_config_hash, engine_version, model_hash,
                       int(opt_simulations), int(opt_seed)], separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


class MetricsCache:
    def __init__(self, directory: str, log=None):
        self.dir = directory
        self.log = log

    def _path(self, key: str) -> str:
        return os.path.join(self.dir, f"metrics-{key}.json")

    def _info(self, msg, *a):
        if self.log:
            self.log.info(msg, *a)

    def _warn(self, msg, *a):
        if self.log:
            self.log.warning(msg, *a)

    def load(self, key: str, node_ids) -> Optional[dict]:
        path = self._path(key)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            self._warn("Metrics cache %s unreadable (%s); recomputing.", os.path.basename(path), type(exc).__name__)
            return None
        if data.get("format") != CACHE_FORMAT or data.get("key") != key:
            return None
        payload = data.get("payload") or {}
        metrics = payload.get("metrics", payload)
        if set(metrics.get("pagerank", {})) != set(node_ids):
            self._warn("Metrics cache %s does not match the graph's nodes; recomputing.", os.path.basename(path))
            return None
        return payload

    def store(self, key: str, payload: dict) -> None:
        os.makedirs(self.dir, exist_ok=True)
        path = self._path(key)
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"format": CACHE_FORMAT, "key": key, "created_at": time.time(), "payload": payload}, f,
                      separators=(",", ":"))
        os.replace(tmp, path)
        self._prune()

    def _prune(self) -> None:
        try:
            files = [os.path.join(self.dir, f) for f in os.listdir(self.dir)
                     if f.startswith("metrics-") and f.endswith(".json")]
            for old in sorted(files, key=os.path.getmtime, reverse=True)[KEEP:]:
                os.remove(old)
        except OSError:
            pass

    def _acquire(self, key: str) -> bool:
        lock = self._path(key) + ".lock"
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(lock) > STALE_LOCK_S:
                    os.remove(lock)
                    return self._acquire(key)
            except OSError:
                pass
            return False

    def _release(self, key: str) -> None:
        try:
            os.remove(self._path(key) + ".lock")
        except OSError:
            pass

    def get_or_compute(self, key: str, node_ids, compute: Callable[[], dict],
                       wait_s: float = WAIT_S) -> Tuple[dict, str]:
        """Returns (payload, source) where source is 'cache', 'computed' or 'computed-uncached'."""
        hit = self.load(key, node_ids)
        if hit is not None:
            return hit, "cache"
        try:
            os.makedirs(self.dir, exist_ok=True)
        except OSError as exc:
            self._warn("Metrics cache directory unusable (%s); computing without a cache.", type(exc).__name__)
            return compute(), "computed-uncached"
        deadline = time.time() + wait_s
        while True:
            if self._acquire(key):
                try:
                    hit = self.load(key, node_ids)  # another process may have finished meanwhile
                    if hit is not None:
                        return hit, "cache"
                    payload = compute()
                    try:
                        self.store(key, payload)
                        self._info("Graph metrics computed and cached (%s).", key)
                        return payload, "computed"
                    except OSError as exc:
                        self._warn("Could not write the metrics cache (%s).", type(exc).__name__)
                        return payload, "computed-uncached"
                finally:
                    self._release(key)
            hit = self.load(key, node_ids)
            if hit is not None:
                return hit, "cache"
            if time.time() > deadline:
                self._warn("Waited %.0f s for another worker's metrics; computing here.", wait_s)
                return compute(), "computed-uncached"
            time.sleep(0.25)
