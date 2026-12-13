"""
Startup: build every long-lived object exactly once per process.

Order: user store (schema migrations, optional admin bootstrap) -> Redis
(optional) -> dataset (validated) -> spread engine -> analytics store
(centrality, Louvain) -> optimizer context -> job runner. shutdown_state()
releases them in reverse order.

Every worker process runs this independently. All results are deterministic
(fixed seeds), and state_digest() fingerprints the dataset and the computed
analytics, so /ready can show that all workers hold identical state.
A dataset failure leaves the API up (health, auth) but not ready: graph
endpoints return 503 with the reason.
"""
from __future__ import annotations

from config import Settings
from database import UserRepository, UserStoreError
from database.graph_repository import load_dataset
from database.snapshot import UserStoreSnapshot
from graphiq_analytics import AnalyticsConfig, AnalyticsStore
from graphiq_analytics.metrics_cache import MetricsCache, cache_key
from graphiq_engine import ENGINE_VERSION, SpreadCache, SpreadEngine, model_from_env
from graphiq_nlp import RelevanceEngine, VocabularyError, coverage_problems, load_vocabulary, text_inventory
from graphiq_opt import OptContext
from state import AppState
import hashlib
import json

from utils.cache import close_redis, connect_redis
from utils.logging import get_logger

from . import auth_service
from .optimization_service import JobRunner
from .result_cache import ResultCache

log = get_logger("bootstrap")


def init_users(state: AppState) -> None:
    s = state.settings
    repo = UserRepository(s.user_db_path)
    try:
        repo.initialise()  # creates or migrates the schema (PRAGMA user_version)
        if s.legacy_users_file:
            n = repo.migrate_legacy_users(s.legacy_users_file)
            if n:
                log.info("Imported %d users from the legacy users file.", n)
        if s.admin_configured:
            repo.upsert_admin(s.admin_username, auth_service.hash_password(s.admin_password))
            log.info("Administrator account %r provisioned from the environment.", s.admin_username)
        else:
            log.info("No ADMIN_USERNAME/ADMIN_PASSWORD set; no administrator account is provisioned.")
        failed = repo.fail_interrupted_jobs()
        if failed:
            log.info("Marked %d interrupted jobs as failed.", failed)
    except UserStoreError as exc:
        log.error("User store unavailable: %s", exc)
    state.users = repo


def init_graph(state: AppState) -> None:
    s = state.settings
    try:
        bundle = load_dataset(s.data_dir, strict=s.strict_data_validation)
        engine = SpreadEngine(bundle.graph, model_from_env(), dataset_hash=bundle.fingerprint,
                              cache=SpreadCache(state.redis, s.spread_cache_ttl,
                                                namespace="" if s.redis_key_prefix == "graphiq" else s.redis_key_prefix))
        cg = engine.cg
        edge_prob = {(cg.ids[u], cg.ids[v]): p for u, v, p in zip(cg.src.tolist(), cg.dst.tolist(), cg.prob.tolist())}
        acfg = AnalyticsConfig(pagerank_alpha=s.pagerank_alpha, betweenness_k=s.analytics_betweenness_k,
                               louvain_seed=s.louvain_seed, louvain_resolution=s.louvain_resolution)
        spread_meta = {"simulation_count": s.spread_opt_simulations, "random_seed": s.spread_opt_seed}

        def compute() -> dict:
            singleton = engine.coverage(s.spread_opt_simulations, s.spread_opt_seed).gains(list(range(cg.n)))
            store = AnalyticsStore(bundle.graph, edge_prob, acfg, dataset_version=bundle.dataset_version,
                                   singleton_spread={cg.ids[i]: float(g) for i, g in enumerate(singleton.tolist())},
                                   spread_meta=spread_meta)
            return {"metrics": store.export_metrics(), "singleton_spread": {v: store.raw[v]["expected_spread"] for v in store.nodes}}

        key = cache_key(bundle.fingerprint, acfg.config_hash, ENGINE_VERSION, engine.model.model_hash,
                        s.spread_opt_simulations, s.spread_opt_seed)
        if s.metrics_cache_enabled:
            payload, source = MetricsCache(s.effective_metrics_cache_dir, log).get_or_compute(key, cg.ids, compute)
        else:
            payload, source = compute(), "computed-uncached"
        analytics = AnalyticsStore(bundle.graph, edge_prob, acfg, dataset_version=bundle.dataset_version,
                                   singleton_spread=payload["singleton_spread"], spread_meta=spread_meta,
                                   precomputed=payload["metrics"])
        state.metrics_source, state.metrics_key = source, key
        opt = OptContext(engine, bundle.graph, analytics.partition,
                         opt_simulations=s.spread_opt_simulations, opt_seed=s.spread_opt_seed,
                         eval_simulations=s.spread_eval_simulations, eval_seed=s.spread_eval_seed)
        opt.features()
        state.bundle, state.engine, state.analytics, state.opt = bundle, engine, analytics, opt
        state.graph_error = None
        state.state_digest = state_digest(state)
        init_nlp(state)
        log.info("Graph ready: dataset %s, %d nodes, %d edges, %d communities (metrics: %s).", bundle.dataset_version,
                 bundle.graph.number_of_nodes(), bundle.graph.number_of_edges(), len(analytics.community_info), source)
    except Exception as exc:  # noqa: BLE001 - reported through /ready and 503 responses
        state.graph_error = f"{type(exc).__name__}: {exc}"
        log.error("Graph failed to load: %s", state.graph_error)


def init_nlp(state: AppState) -> None:
    """Load the vocabulary and audit the dataset for text. Failure disables /nlp only."""
    try:
        vocab = load_vocabulary(state.settings.nlp_vocabulary_path or None)
        nodes = state.bundle.nodes
        problems = coverage_problems(vocab, nodes["niche"], nodes["industry"])
        if problems:
            raise VocabularyError("; ".join(problems))
        state.nlp = RelevanceEngine(vocab)
        state.nlp_inventory = text_inventory(nodes, state.bundle.edges)
        state.nlp_error = None
        log.info("NLP vocabulary %s loaded (%d phrases).", vocab.version, len(vocab.index))
    except Exception as exc:  # noqa: BLE001
        state.nlp, state.nlp_error = None, f"{type(exc).__name__}: {exc}"
        log.error("NLP relevance disabled: %s", state.nlp_error)


def state_digest(state: AppState) -> str:
    """Fingerprint of the dataset plus the computed communities and PageRank (identical in every worker)."""
    an = state.analytics
    payload = {
        "dataset": state.bundle.fingerprint,
        "modularity": round(float(an.modularity), 9),
        "partition": sorted(an.partition.items()),
        "pagerank": sorted((v, round(float(r["pagerank"]), 12)) for v, r in an.raw.items()),
    }
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()[:16]


def build_state(settings: Settings) -> AppState:
    state = AppState(settings=settings)
    if settings.user_store_redis_url:
        # Restore the user store before it is opened (hosts whose disk is wiped on restart).
        state.user_snapshot = UserStoreSnapshot(settings.user_store_redis_url, settings.user_db_path,
                                                interval_s=settings.user_store_snapshot_interval_s,
                                                key_prefix=settings.redis_key_prefix)
        state.user_snapshot.restore()
    init_users(state)
    if state.user_snapshot is not None:
        state.user_snapshot.start()
    state.redis = connect_redis(settings)
    state.result_cache = ResultCache(state.redis, prefix=settings.redis_key_prefix,
                                     ttl_seconds=settings.optimizer_cache_ttl,
                                     lock_ttl_s=settings.cache_lock_ttl_s, lock_wait_s=settings.cache_lock_wait_s)
    init_graph(state)
    state.jobs = JobRunner(state, settings.job_workers)
    return state


def shutdown_state(state: AppState) -> None:
    """Graceful shutdown: stop accepting jobs, wait for running ones, close Redis."""
    try:
        if state.jobs is not None:
            state.jobs.shutdown()
    finally:
        if state.user_snapshot is not None:
            state.user_snapshot.stop()  # final snapshot of the user store
        close_redis(state.redis)
        state.redis = None
        log.info("GraphIQ state released.")
