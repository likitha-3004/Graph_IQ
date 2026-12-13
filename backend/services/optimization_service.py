"""
Optimization service: runs graphiq_opt optimizers and returns ONE contract
(OptimizationResponse) for every algorithm; comparison and background jobs.

Why background jobs exist: measured on the 4,500-creator graph, a full
comparison takes about 11 s at INR 50,000 and about 25 s at INR 150,000
(plain greedy dominates). Synchronous /optimize/compare stays available;
/optimize/compare/jobs runs the same work off the request thread. Job state
lives in the shared SQLite store, so any worker can report it; the work runs
in the worker that accepted it. Cancellation is honoured between algorithms.
"""
from __future__ import annotations

import dataclasses
import json
import math
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from typing import Dict, List, Optional

from pathlib import Path

from graphiq_engine import ENGINE_VERSION
from graphiq_opt import OPTIMIZERS, Filters
from models.requests import ALGORITHM_KEYS, CampaignRequest, CompareRequest
from models.responses import (
    CompareResponse,
    EvaluationInfo,
    JobCreatedResponse,
    JobListResponse,
    JobStatusResponse,
    JobSummary,
    OptimizationResponse,
    OptimizerInfo,
    SelectedInfluencer,
)
from state import AppState
from utils.logging import get_logger

from .dataset_service import check_filters
from .errors import InvalidInput, NotFound, ServiceError, ServiceUnavailable
from .result_cache import source_hash

log = get_logger("optimization")

_ROOT = Path(__file__).resolve().parent.parent
# Source files whose logic shapes an OptimizationResponse. Their digest is part of
# every optimizer cache key, so changing optimizer, engine, analytics or response
# code can never serve a result computed by the old code.
CODE_HASH = source_hash(
    [*sorted((_ROOT / "graphiq_opt").glob("*.py")), *sorted((_ROOT / "graphiq_engine").glob("*.py")),
     *sorted((_ROOT / "graphiq_analytics").glob("*.py")), Path(__file__), _ROOT / "models" / "responses.py"])

ENDPOINTS = {
    "blii": "/api/v1/optimize",
    "greedy": "/api/v1/optimize/greedy",
    "celf": "/api/v1/optimize/celf",
    "celf_pp": "/api/v1/optimize/celf-plus-plus",
    "community": "/api/v1/optimize/community",
    "prefilter_celf": "/api/v1/optimize/prefilter-celf",
    "growth_recency": "/api/v1/optimize/growth-recency",
}
NAMES = {
    "blii": ("BLII", "heuristic"),
    "greedy": ("Greedy (budgeted best-of)", "approximation"),
    "celf": ("CELF", "approximation"),
    "celf_pp": ("CELF++", "approximation"),
    "community": ("Community-aware optimizer", "heuristic"),
    "prefilter_celf": ("Heuristic Pre-filter + CELF", "heuristic"),
    "growth_recency": ("Growth and Recency Heuristic", "heuristic"),
}


def optimizers() -> List[OptimizerInfo]:
    return [OptimizerInfo(key=k, name=NAMES[k][0], classification=NAMES[k][1], endpoint=ENDPOINTS[k])
            for k in ALGORITHM_KEYS]


def _options(key: str, req: CampaignRequest) -> dict:
    if key == "community":
        return {"allocation": req.community_allocation, "max_seeds_per_community": req.max_seeds_per_community,
                "max_budget_share_per_community": req.max_budget_share_per_community,
                "reallocate_leftover": req.reallocate_leftover}
    opts = {"max_seeds": req.max_seeds}
    if key == "prefilter_celf":
        opts["candidate_fraction"] = req.candidate_fraction
    return opts


def request_context(state: AppState, req: CampaignRequest):
    """Per-request optimizer context with locked seeds and eligibility applied (validated)."""
    G, ctx = state.bundle.graph, state.opt
    if not req.locked_seed_ids and req.active_only:
        return ctx
    index = {nid: i for i, nid in enumerate(ctx.engine.cg.ids)}
    locked, cost = [], 0.0
    for nid in req.locked_seed_ids:
        if nid not in index:
            raise InvalidInput(f"Locked seed {nid!r} is not a creator in the graph")
        a = G.nodes[nid]
        if req.active_only and not a.get("account_active", False):
            raise InvalidInput(f"Locked seed {nid!r} is an inactive account (set active_only=false to allow it)")
        c = a.get("cost_quote")
        if not ctx.valid_cost(c):
            raise InvalidInput(f"Locked seed {nid!r} has no valid cost quote")
        cost += float(c)
        locked.append(index[nid])
    if cost > req.budget + 1e-9:
        raise InvalidInput(f"Locked seeds cost INR {cost:,.2f}, more than the budget of INR {req.budget:,.2f}")
    if req.max_seeds is not None and len(locked) > req.max_seeds:
        raise InvalidInput(f"{len(locked)} locked seeds exceed max_seeds={req.max_seeds}")
    return dataclasses.replace(ctx, locked=tuple(locked), active_only=req.active_only)


_SLOTS: Dict[int, threading.BoundedSemaphore] = {}
_SLOTS_LOCK = threading.Lock()


@contextmanager
def slot(state: AppState):
    """Bound the synchronous optimizations running at once in this worker
    (MAX_CONCURRENT_OPTIMIZATIONS). A request that cannot start within
    OPTIMIZATION_QUEUE_TIMEOUT_S gets 503 and is pointed at the background
    job API, instead of piling up threads and memory."""
    s = state.settings
    with _SLOTS_LOCK:
        sem = _SLOTS.setdefault(id(state), threading.BoundedSemaphore(s.max_concurrent_optimizations))
    if not sem.acquire(timeout=s.optimization_queue_timeout_s):
        raise ServiceUnavailable("The optimizer is busy. Retry shortly, or submit a background job "
                                 "(POST /api/v1/optimize/compare/jobs).")
    try:
        yield
    finally:
        sem.release()


def cache_key(state: AppState, key: str, req: CampaignRequest) -> str:
    """Every input that determines the response: the request (minus use_cache),
    the algorithm, its options, the optimizer and evaluation worlds, and the
    analytics state (PageRank and influence score appear in each row). The
    dataset fingerprint, probability-model hash, engine version and code hash
    form the namespace."""
    ctx, engine = state.opt, state.engine
    inputs = {
        "algorithm": key,
        "request": req.model_dump(mode="json", exclude={"use_cache", "algorithms"}),
        "options": _options(key, req),
        "optimizer_worlds": [ctx.opt_simulations, ctx.opt_seed],
        "evaluation_worlds": [ctx.eval_simulations, ctx.eval_seed],
        "analytics_state": state.state_digest,
        "metrics_key": state.metrics_key,
    }
    return state.result_cache.key("optimizer", dataset=engine.dataset_hash, model=engine.model.model_hash,
                                  engine=ENGINE_VERSION, code=CODE_HASH, label=key, inputs=inputs)


def run(state: AppState, key: str, req: CampaignRequest, deprecated_path: Optional[str] = None,
        validate: bool = True) -> OptimizationResponse:
    """Validate, then return the optimizer result from the cache or compute it.
    Validation always runs, so invalid requests fail exactly as before."""
    if validate:
        check_filters(state, req.niche_filter, req.industry_filter)
    ctx = request_context(state, req)
    cache = state.result_cache
    if cache is None:
        resp = _compute(state, key, req, ctx)
        resp.deprecated_path = deprecated_path
        return resp
    value, meta = cache.get_or_compute(
        cache_key(state, key, req),
        lambda: _compute(state, key, req, ctx).model_dump(mode="json", exclude={"deprecated_path", "cached"}),
        bypass=not req.use_cache)
    if meta["status"] == "hit":
        log.info("optimizer cache hit: %s (saved %.0f ms)", key, meta.get("original_compute_ms", 0))
    else:
        log.info("optimizer cache %s: %s computed in %.0f ms", meta["status"], key, meta["compute_ms"])
    return OptimizationResponse(**value, cached=meta["status"] == "hit", deprecated_path=deprecated_path)


def _compute(state: AppState, key: str, req: CampaignRequest, ctx) -> OptimizationResponse:
    G = state.bundle.graph
    locked_ids = set(req.locked_seed_ids)
    an = state.analytics

    def metric(nid: str, k: str):
        if an is None or nid not in an.raw:
            return None
        v = an.default_scores[nid]["score"] if k == "influence_score" else an.raw[nid].get(k)
        return round(float(v), 8) if v is not None and math.isfinite(float(v)) else None
    t0 = time.perf_counter()
    res = OPTIMIZERS[key](ctx, req.budget, Filters(niche=req.niche_filter, industry=req.industry_filter),
                          **_options(key, req))
    exec_ms = (time.perf_counter() - t0) * 1000
    t1 = time.perf_counter()
    ev = state.engine.expected_spread(res.seeds, ctx.eval_simulations, ctx.eval_seed)
    eval_ms = (time.perf_counter() - t1) * 1000
    spread = ev.expected_spread
    rows = []
    for r in res.audit:
        a = G.nodes[r.influencer_id]
        rows.append(SelectedInfluencer(
            selection_order=r.selection_order, influencer_id=r.influencer_id, name=a.get("influencer_name"),
            industry=a.get("industry"), niche=a.get("niche"), platform=a.get("platform"),
            followers=a.get("followers"), cost=round(r.cost, 2),
            remaining_budget_before=round(r.remaining_budget_before, 2),
            remaining_budget_after=round(r.remaining_budget_after, 2),
            expected_spread_before=round(r.expected_spread_before, 6),
            expected_spread_after=round(r.expected_spread_after, 6), marginal_gain=round(r.marginal_gain, 6),
            selection_ratio=r.selection_ratio, community_id=r.community, selection_reason=r.selection_reason,
            locked=r.influencer_id in locked_ids, account_active=bool(a.get("account_active", False)),
            pagerank=metric(r.influencer_id, "pagerank"), influence_score=metric(r.influencer_id, "influence_score")))
    total_cost = res.total_cost
    return OptimizationResponse(
        algorithm=key, algorithm_name=res.name, implementation_type=res.implementation_type,
        classification=res.classification, approximation_guarantee=res.guarantee, budget=req.budget,
        selected_influencers=rows, seed_ids=res.seeds, seed_count=len(res.seeds),
        total_cost=round(total_cost, 2), remaining_budget=round(res.remaining_budget, 2),
        expected_ic_spread=round(spread, 4), spread_percentage=round(ev.spread_percentage, 4),
        cost_per_activated_node=round(total_cost / spread, 4) if spread > 0 else None,
        marginal_gain_history=[round(r.marginal_gain, 6) for r in res.audit],
        execution_time_ms=round(exec_ms, 2), gain_evaluations=res.gain_evaluations,
        optimizer_world_spread=round(res.optimizer_spread, 6), dataset_hash=state.engine.dataset_hash,
        evaluation=EvaluationInfo(simulation_count=ev.simulation_count, random_seed=ev.random_seed,
                                  standard_deviation=round(ev.standard_deviation, 4),
                                  confidence_interval=[round(x, 4) for x in ev.confidence_interval],
                                  eligible_node_count=ev.eligible_node_count,
                                  probability_model_hash=state.engine.model.model_hash,
                                  evaluation_time_ms=round(eval_ms, 2)),
        seed_followers_total=sum(int(G.nodes[s].get("followers", 0)) for s in res.seeds),
        details={**res.details, "locked_seed_ids": list(req.locked_seed_ids), "active_only": req.active_only},
        message=None if res.seeds else "No eligible creator fits the budget and filters.",
    )


def _duration(job: dict) -> Optional[float]:
    from datetime import datetime
    try:
        if job.get("started_at") and job.get("finished_at"):
            return round((datetime.fromisoformat(job["finished_at"]) - datetime.fromisoformat(job["started_at"])).total_seconds(), 3)
    except ValueError:
        pass
    return None


class Cancelled(Exception):
    pass


def compare(state: AppState, req: CompareRequest, should_cancel=None) -> CompareResponse:
    check_filters(state, req.niche_filter, req.industry_filter)
    keys = list(req.algorithms or ALGORITHM_KEYS)
    t0 = time.perf_counter()
    results: Dict[str, OptimizationResponse] = {}
    failures: Dict[str, str] = {}
    for k in keys:
        if should_cancel is not None and should_cancel():
            raise Cancelled()
        try:
            results[k] = run(state, k, req, validate=False)
        except (ServiceError, Cancelled):
            raise          # request problems and cancellation apply to the whole comparison
        except Exception as exc:  # noqa: BLE001 - one optimizer failing must not hide the others
            log.exception("optimizer %s failed during comparison", k)
            failures[k] = f"{type(exc).__name__}: the optimizer failed; see the server log."
    if not results:
        raise RuntimeError("every optimizer failed: " + ", ".join(sorted(failures)))
    ranking = sorted(results, key=lambda k: (-results[k].expected_ic_spread, results[k].total_cost, k))
    ctx = state.opt
    return CompareResponse(
        budget=req.budget, filters={"niche": req.niche_filter, "industry": req.industry_filter},
        algorithms=keys, ranking_by_expected_spread=ranking,
        methodology={
            "objective": "sigma(S): expected distinct activated creators, seeds included (Independent Cascade)",
            "optimizer_worlds": {"simulation_count": ctx.opt_simulations, "random_seed": ctx.opt_seed},
            "evaluation_worlds": {"simulation_count": ctx.eval_simulations, "random_seed": ctx.eval_seed},
            "dataset_hash": state.engine.dataset_hash,
            "probability_model": state.engine.probability_model_info(),
            "eligible_node_count": state.engine.eligible_node_count,
        },
        results=results, failures=failures, execution_time_ms=round((time.perf_counter() - t0) * 1000, 2))


# ── background jobs ────────────────────────────────────────────────────────
class JobRunner:
    def __init__(self, state: AppState, workers: int = 2):
        self.state = state
        self.pool = ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="graphiq-job")
        self._stopping = False

    def _repo(self):
        return self.state.users

    def submit_compare(self, owner: str, req: CompareRequest, campaign_id: Optional[str] = None,
                       retry_of: Optional[str] = None, attempt: int = 1) -> JobCreatedResponse:
        self.state.require_graph()
        check_filters(self.state, req.niche_filter, req.industry_filter)
        # Validate locked seeds, eligibility and budget now, so a bad request is a 422
        # here (as on the synchronous /compare) instead of a queued job that fails later.
        request_context(self.state, req)
        job_id = uuid.uuid4().hex
        run_id = uuid.uuid4().hex if campaign_id else None
        try:
            repo = self._repo()
            repo.create_job(job_id, "compare", owner, req.model_dump(), campaign_id=campaign_id,
                            retry_of=retry_of, attempt=attempt)
            if campaign_id:
                repo.add_run(run_id, campaign_id, owner, "comparison", None, "queued", req.model_dump(),
                             summary={"budget": req.budget}, job_id=job_id)
        except Exception as exc:  # noqa: BLE001
            log.error("Job store unavailable: %s", exc)
            raise ServiceUnavailable("Job store unavailable. Try again shortly.") from exc
        self.pool.submit(self._run_compare, job_id, req)
        return JobCreatedResponse(job_id=job_id, status="queued", status_url=f"/api/v1/jobs/{job_id}",
                                  campaign_id=campaign_id, run_id=run_id, retry_of=retry_of, attempt=attempt)

    def retry(self, owner: str, job_id: str) -> JobCreatedResponse:
        """Safe retry: only a failed or cancelled job, only by its owner, with the same request.
        Calling it again returns the existing retry instead of starting another."""
        job = self._owned(owner, job_id)
        if job["status"] not in ("failed", "cancelled"):
            raise InvalidInput(f"Only failed or cancelled jobs can be retried (this one is {job['status']}).")
        existing = self._repo().find_retry(job_id)
        if existing:
            return JobCreatedResponse(job_id=existing["id"], status="queued", status_url=f"/api/v1/jobs/{existing['id']}",
                                      campaign_id=existing.get("campaign_id"), retry_of=job_id,
                                      attempt=int(existing.get("attempt") or 2))
        req = CompareRequest(**json.loads(job["request_json"]))
        cid = job.get("campaign_id")
        if cid and not self._repo().get_campaign(cid, owner):
            cid = None  # the campaign was deleted since; retry without recording into it
        return self.submit_compare(owner, req, campaign_id=cid, retry_of=job_id, attempt=int(job.get("attempt") or 1) + 1)

    def list_for(self, owner: str, limit: int = 50) -> JobListResponse:
        try:
            rows = self._repo().list_jobs(owner, limit)
        except Exception as exc:  # noqa: BLE001
            log.error("Job store unavailable: %s", exc)
            raise ServiceUnavailable("Job store unavailable. Try again shortly.") from exc
        return JobListResponse(count=len(rows), items=[JobSummary(
            job_id=r["id"], kind=r["kind"], status=r["status"], campaign_id=r.get("campaign_id"),
            retry_of=r.get("retry_of"), attempt=int(r.get("attempt") or 1), created_at=r["created_at"],
            started_at=r["started_at"], finished_at=r["finished_at"], duration_s=_duration(r), error=r["error"])
            for r in rows])

    def _owned(self, owner: str, job_id: str) -> dict:
        try:
            job = self._repo().get_job(job_id)
        except Exception as exc:  # noqa: BLE001
            log.error("Job store unavailable: %s", exc)
            raise ServiceUnavailable("Job store unavailable. Try again shortly.") from exc
        if not job or job["owner"] != owner:
            raise NotFound(f"Job {job_id} not found.")
        return job

    def _cancel_requested(self, job_id: str) -> bool:
        if self._stopping:
            return True
        job = self._repo().get_job(job_id)
        return bool(job and job["cancel_requested"])

    def _run_compare(self, job_id: str, req: CompareRequest) -> None:
        repo = self._repo()

        def finish(status, result=None, error=None):
            repo.mark_job(job_id, status, result=result, error=error)
            summary = None
            if result is not None:
                leader = result["ranking_by_expected_spread"][0] if result.get("ranking_by_expected_spread") else None
                best = result["results"].get(leader) if leader else None
                summary = {"budget": req.budget, "leader": leader,
                           "seed_ids": best["seed_ids"] if best else [], "seed_count": best["seed_count"] if best else 0,
                           "total_cost": best["total_cost"] if best else None,
                           "expected_spread": best["expected_ic_spread"] if best else None,
                           "dataset_version": self.state.bundle.dataset_version if self.state.bundle else None}
            repo.finish_run_for_job(job_id, status, summary=summary, result=result, error=error)

        try:
            if self._cancel_requested(job_id):
                finish("cancelled")
                return
            repo.mark_job(job_id, "running")
            repo.finish_run_for_job(job_id, "running")
            out = compare(self.state, req, should_cancel=lambda: self._cancel_requested(job_id))
            finish("completed", result=out.model_dump())
        except Cancelled:
            finish("cancelled")
        except Exception as exc:  # noqa: BLE001 - recorded on the job
            log.exception("job %s failed", job_id)
            try:
                finish("failed", error=f"{type(exc).__name__}: {exc}")
            except Exception:  # noqa: BLE001
                pass

    def status(self, owner: str, job_id: str) -> JobStatusResponse:
        try:
            job = self._repo().get_job(job_id)
        except Exception as exc:  # noqa: BLE001
            log.error("Job store unavailable: %s", exc)
            raise ServiceUnavailable("Job store unavailable. Try again shortly.") from exc
        if not job or job["owner"] != owner:
            raise NotFound(f"Job {job_id} not found.")
        result = CompareResponse(**json.loads(job["result_json"])) if job["result_json"] else None
        return JobStatusResponse(job_id=job["id"], kind=job["kind"], status=job["status"],
                                 created_at=job["created_at"], started_at=job["started_at"],
                                 finished_at=job["finished_at"], cancel_requested=bool(job["cancel_requested"]),
                                 error=job["error"], campaign_id=job.get("campaign_id"), retry_of=job.get("retry_of"),
                                 attempt=int(job.get("attempt") or 1), duration_s=_duration(job), result=result)

    def cancel(self, owner: str, job_id: str) -> JobStatusResponse:
        cur = self.status(owner, job_id)
        if cur.status in ("queued", "running"):
            self._repo().update_job(job_id, cancel_requested=1)
            if cur.status == "queued":
                self._repo().mark_job(job_id, "cancelled")
                self._repo().finish_run_for_job(job_id, "cancelled")
        return self.status(owner, job_id)

    def shutdown(self, timeout_s: float = 10.0) -> None:
        """Graceful stop: queued jobs are dropped, running jobs stop at the next algorithm boundary
        (marked cancelled), and the pool is joined for at most timeout_s seconds."""
        import threading

        self._stopping = True
        self.pool.shutdown(wait=False, cancel_futures=True)
        t = threading.Thread(target=self.pool.shutdown, kwargs={"wait": True}, daemon=True)
        t.start()
        t.join(timeout_s)
