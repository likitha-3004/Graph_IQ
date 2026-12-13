"""
Campaigns (Phase 10): a user's saved optimisation settings, budget, selected
portfolio and the full history of optimisation, simulation, comparison and
relevance runs.

Ownership is enforced in every query (database/user_repository.py filters on
owner), so another user's campaign or run is indistinguishable from a missing
one: 404, never 403, which would confirm that the id exists. The graph, engine
and analytics stay shared and read-only; a campaign stores only ids, settings
and results.

Every run reuses the same services the stateless endpoints use, so a campaign
result is exactly what /api/v1/optimize/*, /evaluate/monte-carlo and
/nlp/score-relevance would return for the same inputs.
"""
from __future__ import annotations

import json
import uuid
from typing import List, Optional

from database import UserStoreError
from models.requests import (
    CampaignCompareRequest,
    CampaignCreateRequest,
    CampaignOptimizeRequest,
    CampaignPortfolioRequest,
    CampaignRelevanceRequest,
    CampaignRequest,
    CampaignSimulateRequest,
    CampaignUpdateRequest,
    CompareRequest,
)
from models.responses import (
    CampaignConfig,
    CampaignDeletedResponse,
    CampaignDetail,
    CampaignListResponse,
    CampaignRelevanceResponse,
    CampaignRunListResponse,
    CampaignRunResponse,
    CampaignRunSummary,
    CampaignSummary,
    CompareResponse,
    JobCreatedResponse,
    MonteCarloResponse,
    OptimizationResponse,
    PortfolioMember,
)
from state import AppState
from utils.logging import get_logger

from . import nlp_service
from . import optimization_service as opt
from . import propagation_service as prop
from .errors import InvalidInput, NotFound, ServiceUnavailable

log = get_logger("campaigns")
CONFIG_KEYS = ("niche_filter", "industry_filter", "max_seeds", "active_only", "locked_seed_ids", "keywords", "algorithm")


def _repo(state: AppState):
    return state.users


def _db(fn):
    try:
        return fn()
    except UserStoreError as exc:
        log.error("Campaign store unavailable: %s", exc)
        raise ServiceUnavailable("Campaign store unavailable. Try again shortly.") from exc


def _get(state: AppState, owner: str, cid: str) -> dict:
    row = _db(lambda: _repo(state).get_campaign(cid, owner))
    if not row:
        raise NotFound(f"Campaign {cid} not found.")
    return row


def _config(row: dict) -> dict:
    return json.loads(row["config_json"])


def _portfolio(state: AppState, row: dict) -> List[PortfolioMember]:
    ids = json.loads(row["portfolio_json"]) if row.get("portfolio_json") else []
    G = state.bundle.graph if state.bundle else None
    out = []
    for v in ids:
        a = G.nodes[v] if G is not None and v in G else {}
        out.append(PortfolioMember(influencer_id=v, name=a.get("influencer_name"), industry=a.get("industry"),
                                   niche=a.get("niche"), cost=round(float(a.get("cost_quote", 0.0)), 2)))
    return out


def _run_summary(r: dict) -> CampaignRunSummary:
    s = json.loads(r["summary_json"]) if r.get("summary_json") else {}
    return CampaignRunSummary(run_id=r["id"], kind=r["kind"], algorithm=r.get("algorithm"), status=r["status"],
                              job_id=r.get("job_id"), created_at=r["created_at"], finished_at=r.get("finished_at"),
                              error=r.get("error"), **s)


def _detail(state: AppState, row: dict) -> CampaignDetail:
    cfg = _config(row)
    port = _portfolio(state, row)
    runs = _db(lambda: _repo(state).list_runs(row["id"], row["owner"], limit=10))
    return CampaignDetail(campaign_id=row["id"], owner=row["owner"], name=row["name"], description=row["description"],
                          budget=row["budget"], config=CampaignConfig(**cfg), portfolio=port,
                          portfolio_total_cost=round(sum(p.cost for p in port), 2),
                          portfolio_run_id=row.get("portfolio_run_id"), created_at=row["created_at"],
                          updated_at=row["updated_at"], recent_runs=[_run_summary(r) for r in runs])


def _validate_config(state: AppState, cfg: dict, budget: float) -> None:
    """Same checks a direct optimisation would apply, done when the campaign is saved."""
    state.require_graph()
    opt.check_filters(state, cfg.get("niche_filter"), cfg.get("industry_filter"))
    opt.request_context(state, _campaign_request(cfg, budget))


def _campaign_request(cfg: dict, budget: float) -> CampaignRequest:
    return CampaignRequest(budget=budget, niche_filter=cfg.get("niche_filter"), industry_filter=cfg.get("industry_filter"),
                           max_seeds=cfg.get("max_seeds"), locked_seed_ids=cfg.get("locked_seed_ids") or [],
                           active_only=cfg.get("active_only", True))


# ── CRUD ───────────────────────────────────────────────────────────────────
def create(state: AppState, owner: str, req: CampaignCreateRequest) -> CampaignDetail:
    cfg = {k: getattr(req, k) for k in CONFIG_KEYS}
    _validate_config(state, cfg, req.budget)
    cid = uuid.uuid4().hex
    row = _db(lambda: _repo(state).create_campaign(cid, owner, req.name, req.description, req.budget, cfg))
    return _detail(state, row)


def list_for(state: AppState, owner: str) -> CampaignListResponse:
    rows = _db(lambda: _repo(state).list_campaigns(owner))
    items = [CampaignSummary(campaign_id=r["id"], name=r["name"], description=r["description"], budget=r["budget"],
                             algorithm=_config(r).get("algorithm", "celf"),
                             portfolio_size=len(json.loads(r["portfolio_json"])) if r.get("portfolio_json") else 0,
                             run_count=int(r.get("run_count") or 0), created_at=r["created_at"],
                             updated_at=r["updated_at"]) for r in rows]
    return CampaignListResponse(count=len(items), items=items)


def get(state: AppState, owner: str, cid: str) -> CampaignDetail:
    return _detail(state, _get(state, owner, cid))


def update(state: AppState, owner: str, cid: str, req: CampaignUpdateRequest) -> CampaignDetail:
    row = _get(state, owner, cid)
    changes = req.model_dump(exclude_unset=True)
    cfg = _config(row)
    nullable = ("niche_filter", "industry_filter", "max_seeds")   # explicit null clears these
    for k in CONFIG_KEYS:
        if k in changes and (changes[k] is not None or k in nullable):
            cfg[k] = changes[k]
    budget = changes["budget"] if changes.get("budget") is not None else row["budget"]
    _validate_config(state, cfg, budget)
    fields = {"config_json": json.dumps(cfg)}
    for k in ("name", "description", "budget"):
        if k in changes and (changes[k] is not None or k == "description"):
            fields[k] = changes[k]
    _db(lambda: _repo(state).update_campaign(cid, owner, **fields))
    return get(state, owner, cid)


def delete(state: AppState, owner: str, cid: str) -> CampaignDeletedResponse:
    if not _db(lambda: _repo(state).delete_campaign(cid, owner)):
        raise NotFound(f"Campaign {cid} not found.")
    return CampaignDeletedResponse(campaign_id=cid, deleted=True)


# ── runs ───────────────────────────────────────────────────────────────────
def _record(state: AppState, owner: str, cid: str, kind: str, algorithm: Optional[str], request: dict,
            summary: dict, result: dict) -> str:
    rid = uuid.uuid4().hex
    _db(lambda: _repo(state).add_run(rid, cid, owner, kind, algorithm, "completed", request, summary, result))
    return rid


def optimize(state: AppState, owner: str, cid: str, req: CampaignOptimizeRequest) -> CampaignRunResponse:
    row = _get(state, owner, cid)
    cfg = _config(row)
    algorithm = req.algorithm or cfg.get("algorithm", "celf")
    creq = _campaign_request(cfg, row["budget"])
    with opt.slot(state):
        res: OptimizationResponse = opt.run(state, algorithm, creq)
    ev = res.evaluation
    summary = {"budget": row["budget"], "seed_ids": res.seed_ids, "seed_count": res.seed_count,
               "total_cost": res.total_cost, "expected_spread": res.expected_ic_spread,
               "confidence_interval": list(ev.confidence_interval), "simulation_count": ev.simulation_count,
               "random_seed": ev.random_seed, "dataset_version": state.bundle.dataset_version}
    rid = _record(state, owner, cid, "optimization", algorithm, creq.model_dump(), summary, res.model_dump())
    # the newest optimisation becomes the selected portfolio (the user can pick another run later)
    _db(lambda: _repo(state).update_campaign(cid, owner, portfolio_json=json.dumps(res.seed_ids), portfolio_run_id=rid))
    run = _db(lambda: _repo(state).get_run(rid, cid, owner))
    return CampaignRunResponse(campaign_id=cid, run=_run_summary(run), optimization=res)


def simulate(state: AppState, owner: str, cid: str, req: CampaignSimulateRequest) -> CampaignRunResponse:
    row = _get(state, owner, cid)
    seeds = req.seed_ids or (json.loads(row["portfolio_json"]) if row.get("portfolio_json") else [])
    if not seeds:
        raise InvalidInput("The campaign has no selected portfolio yet; run an optimisation or pass seed_ids.")
    res: MonteCarloResponse = prop.monte_carlo(state, seeds, req.num_simulations, req.random_seed)
    G = state.bundle.graph
    summary = {"budget": row["budget"], "seed_ids": res.seed_ids, "seed_count": len(res.seed_ids),
               "total_cost": round(sum(float(G.nodes[s]["cost_quote"]) for s in res.seed_ids), 2),
               "expected_spread": res.expected_spread, "confidence_interval": list(res.confidence_interval),
               "simulation_count": res.simulation_count, "random_seed": res.random_seed,
               "dataset_version": state.bundle.dataset_version}
    rid = _record(state, owner, cid, "simulation", None, req.model_dump() | {"seed_ids": seeds}, summary,
                  res.model_dump())
    return CampaignRunResponse(campaign_id=cid, run=_run_summary(_db(lambda: _repo(state).get_run(rid, cid, owner))),
                               simulation=res)


def relevance(state: AppState, owner: str, cid: str) -> CampaignRunResponse:
    row = _get(state, owner, cid)
    cfg = _config(row)
    industries = [cfg["industry_filter"]] if cfg.get("industry_filter") else []
    niches = [cfg["niche_filter"]] if cfg.get("niche_filter") else []
    if not (cfg.get("keywords") or industries or niches or row["description"]):
        raise InvalidInput("Add keywords, an industry or niche filter, or a description to score relevance.")
    try:
        req = CampaignRelevanceRequest(campaign_name=row["name"][:120], campaign_description=row["description"],
                                       keywords=cfg.get("keywords") or [], industries=industries, niches=niches,
                                       active_only=cfg.get("active_only", True), top_n=20)
    except ValueError as exc:
        raise InvalidInput(f"Campaign settings are not a valid relevance brief: {exc}") from exc
    res: CampaignRelevanceResponse = nlp_service.campaign_relevance(state, req)
    summary = {"budget": row["budget"], "seed_ids": [i.influencer_id for i in res.items], "seed_count": len(res.items),
               "total_matches": res.total_matches, "dataset_version": state.bundle.dataset_version}
    rid = _record(state, owner, cid, "relevance", None, req.model_dump(), summary, res.model_dump())
    return CampaignRunResponse(campaign_id=cid, run=_run_summary(_db(lambda: _repo(state).get_run(rid, cid, owner))),
                               relevance=res)


def compare_job(state: AppState, owner: str, cid: str, req: CampaignCompareRequest) -> JobCreatedResponse:
    row = _get(state, owner, cid)
    cfg = _config(row)
    creq = CompareRequest(**_campaign_request(cfg, row["budget"]).model_dump(), algorithms=req.algorithms)
    return state.jobs.submit_compare(owner, creq, campaign_id=cid)


def select_portfolio(state: AppState, owner: str, cid: str, req: CampaignPortfolioRequest) -> CampaignDetail:
    row = _get(state, owner, cid)
    if req.run_id:
        run = _db(lambda: _repo(state).get_run(req.run_id, cid, owner))
        if not run:
            raise NotFound(f"Run {req.run_id} not found in this campaign.")
        if run["kind"] != "optimization" or run["status"] != "completed":
            raise InvalidInput("Only a completed optimisation run can be selected as the portfolio.")
        seeds, rid = json.loads(run["summary_json"])["seed_ids"], run["id"]
    else:
        prop._known(state, req.seed_ids)
        seeds, rid = req.seed_ids, None
        G = state.bundle.graph
        cost = sum(float(G.nodes[s]["cost_quote"]) for s in seeds)
        if cost > row["budget"] + 1e-6:
            raise InvalidInput(f"The portfolio costs INR {cost:,.2f}, more than the campaign budget of "
                               f"INR {row['budget']:,.2f}.")
    _db(lambda: _repo(state).update_campaign(cid, owner, portfolio_json=json.dumps(seeds), portfolio_run_id=rid))
    return get(state, owner, cid)


def runs(state: AppState, owner: str, cid: str, kind: Optional[str]) -> CampaignRunListResponse:
    _get(state, owner, cid)
    rows = _db(lambda: _repo(state).list_runs(cid, owner, kind))
    return CampaignRunListResponse(campaign_id=cid, count=len(rows), items=[_run_summary(r) for r in rows])


def run_detail(state: AppState, owner: str, cid: str, rid: str) -> CampaignRunResponse:
    _get(state, owner, cid)
    r = _db(lambda: _repo(state).get_run(rid, cid, owner))
    if not r:
        raise NotFound(f"Run {rid} not found in this campaign.")
    result = json.loads(r["result_json"]) if r.get("result_json") else None
    kw = {}
    if result is not None:
        model = {"optimization": OptimizationResponse, "simulation": MonteCarloResponse,
                 "relevance": CampaignRelevanceResponse, "comparison": CompareResponse}[r["kind"]]
        kw[r["kind"]] = model(**result)
    return CampaignRunResponse(campaign_id=cid, run=_run_summary(r), **kw)
