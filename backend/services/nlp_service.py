"""
Campaign relevance over creator metadata (graphiq_nlp).

The dataset holds no free text (see /api/v1/nlp/capabilities), so:
  * relevance is taxonomy/keyword matching against niche and industry labels;
  * semantic_similarity_score and sentiment_score are null, and the response
    says why;
  * names are placeholders and are never matched.
"""
from __future__ import annotations

from typing import Dict, Tuple

from graphiq_nlp import QueryError, capabilities, classify_columns
from graphiq_nlp.relevance import Match, ParsedQuery, ProfileScore
from models.requests import CampaignRelevanceRequest
from models.responses import (
    CampaignRankingItem,
    CampaignRankingResponse,
    CampaignRelevanceResponse,
    NLPCapabilities,
    NLPCapabilitiesResponse,
    ParsedQueryInfo,
    ParsedTerm,
    RelevanceItem,
)
from state import AppState

from .errors import InvalidInput, ServiceUnavailable

METHOD = ("B2B taxonomy and keyword matching over each creator's niche and industry labels "
          "(token normalisation, longest-phrase matching, configurable synonym vocabulary). "
          "No language model, no embeddings, no sentiment model.")
NOTE = ("The dataset contains no bios, posts, messages, comments or reviews, so every creator in the same "
        "niche receives the same relevance score; tie_break orders them without changing the score. "
        "Semantic similarity and sentiment are reported as unavailable instead of being estimated.")


def _engine(state: AppState):
    state.require_graph()
    if state.nlp is None:
        raise ServiceUnavailable(f"NLP relevance unavailable: {state.nlp_error or 'not initialised'}")
    return state.nlp


def _caps(state: AppState) -> NLPCapabilities:
    return NLPCapabilities(**capabilities(state.nlp_inventory or []))


def capabilities_report(state: AppState) -> NLPCapabilitiesResponse:
    eng = _engine(state)
    v = eng.vocab
    return NLPCapabilitiesResponse(
        capabilities=_caps(state),
        text_inventory=state.nlp_inventory,
        column_types={"nodes": classify_columns(state.bundle.nodes), "edges": classify_columns(state.bundle.edges)},
        vocabulary=v.summary(),
        industries={k: list(a) for k, a in v.industries.items()},
        niches=v.terms(),
    )


def _term(m: Match) -> ParsedTerm:
    return ParsedTerm(term=m.term, phrase=m.phrase, kind=m.kind, target=m.target, strength=round(m.strength, 6))


def _query_info(q: ParsedQuery) -> ParsedQueryInfo:
    return ParsedQueryInfo(
        keywords=q.keywords, ignored_terms=q.ignored_terms, unmatched_keywords=q.unmatched_keywords,
        keyword_terms=[_term(m) for k in q.scorable_keywords for m in q.keyword_matches[k]],
        resolved_niches=q.niches, resolved_industries=q.industries,
        campaign_text_supplied=q.text_supplied, campaign_text_terms=[_term(m) for m in q.text_matches])


def _parse(state: AppState, req: CampaignRelevanceRequest) -> ParsedQuery:
    eng = _engine(state)
    try:
        return eng.parse(keywords=req.keywords, niches=req.niches, industries=req.industries,
                         campaign_name=req.campaign_name, campaign_description=req.campaign_description,
                         target_audience=req.target_audience)
    except QueryError as exc:
        raise InvalidInput(str(exc)) from exc


def _empty_message(q: ParsedQuery) -> str:
    parts = []
    if q.ignored_terms:
        parts.append(f"ignored generic terms: {', '.join(q.ignored_terms)}")
    if q.unmatched_keywords:
        parts.append(f"no vocabulary match for: {', '.join(q.unmatched_keywords)}")
    if q.text_supplied and not q.text_matches:
        parts.append("campaign text contained no vocabulary terms")
    return "Nothing in the request maps to a niche or industry" + (f" ({'; '.join(parts)})" if parts else "") + "."


def _tie_value(state: AppState, v: str, key: str) -> float:
    if key == "expected_spread":
        return float(state.analytics.raw[v]["expected_spread"])
    if key == "influencer_id":
        return 0.0
    return float(state.bundle.graph.nodes[v].get(key) or 0.0)


def _score_all(state: AppState, req: CampaignRelevanceRequest, q: ParsedQuery):
    """Score every creator. Returns (kept, n_scored, n_inactive, n_below)."""
    eng = state.nlp
    G = state.bundle.graph
    profiles: Dict[Tuple[str, str], ProfileScore] = {}
    kept, n_scored, n_inactive, n_below = [], 0, 0, 0
    if not q.components:
        return kept, 0, 0, 0
    for v in G.nodes():
        a = G.nodes[v]
        key = (a["niche"], a["industry"])
        if key not in profiles:
            profiles[key] = eng.score_profile(q, *key)
        p = profiles[key]
        final, _ = eng.final_score(p.keyword_relevance_score)
        if final <= 0:
            continue
        n_scored += 1
        if req.active_only and not a.get("account_active", False):
            n_inactive += 1
            continue
        if round(final, 6) < req.min_score:
            n_below += 1
            continue
        kept.append((final, v, p))
    tb = req.tie_break
    kept.sort(key=lambda t: (-t[0], -_tie_value(state, t[1], tb), t[1]))
    return kept, n_scored, n_inactive, n_below


def _item(state: AppState, rank: int, final: float, v: str, p: ProfileScore, tie_break: str) -> dict:
    a = state.bundle.graph.nodes[v]
    return dict(
        rank=rank, influencer_id=v, name=a.get("influencer_name"), niche=a["niche"], industry=a["industry"],
        platform=a.get("platform"), followers=a.get("followers"), cost_quote=a.get("cost_quote"),
        account_active=bool(a.get("account_active", False)),
        keyword_relevance_score=round(p.keyword_relevance_score, 4), semantic_similarity_score=None,
        sentiment_score=None, final_relevance_score=round(final, 4), score_breakdown=p.breakdown,
        matched_keywords=p.matched_keywords, unmatched_keywords=p.unmatched_keywords,
        matched_text_terms=p.matched_text_terms, explanation=p.explanation,
        tie_break_value=None if tie_break == "influencer_id" else round(_tie_value(state, v, tie_break), 6))


def campaign_relevance(state: AppState, req: CampaignRelevanceRequest) -> CampaignRelevanceResponse:
    q = _parse(state, req)
    kept, n_scored, n_inactive, n_below = _score_all(state, req, q)
    _, final_w = state.nlp.final_score(0.0)
    items = [RelevanceItem(**_item(state, i, f, v, p, req.tie_break))
             for i, (f, v, p) in enumerate(kept[:req.top_n], 1)]
    msg = None
    if not q.components or n_scored == 0:
        msg = _empty_message(q)
    elif not kept:
        msg = (f"{n_scored} creators matched, but none passed the filters "
               f"(below min_score {req.min_score}: {n_below}; inactive excluded: {n_inactive}).")
    return CampaignRelevanceResponse(
        method=METHOD, query=_query_info(q), component_weights={k: round(w, 6) for k, w in q.components.items()},
        final_weights=final_w, min_score=req.min_score, top_n=req.top_n, active_only=req.active_only,
        tie_break=req.tie_break, total_scored=n_scored, excluded_inactive=n_inactive,
        excluded_below_threshold=n_below, total_matches=len(kept), items=items, capabilities=_caps(state),
        vocabulary_version=state.nlp.vocab.version, dataset_version=state.bundle.dataset_version,
        message=msg, note=NOTE)


def campaign_ranking(state: AppState, req: CampaignRelevanceRequest) -> CampaignRankingResponse:
    """Relevant creators (score >= min_score) ranked by final_relevance_score x sigma({v}) / max sigma."""
    q = _parse(state, req)
    kept, n_scored, _, n_below = _score_all(state, req, q)
    raw = state.analytics.raw
    max_sp = max((raw[v]["expected_spread"] for v in state.analytics.nodes), default=1.0) or 1.0
    ranked = sorted(((f * raw[v]["expected_spread"] / max_sp, f, v, p) for f, v, p in kept),
                    key=lambda t: (-t[0], t[2]))
    items = []
    for i, (cs, f, v, p) in enumerate(ranked[:req.top_n], 1):
        d = _item(state, i, f, v, p, req.tie_break)
        d.update(expected_spread_singleton=round(raw[v]["expected_spread"], 4), campaign_score=round(cs, 6))
        items.append(CampaignRankingItem(**d))
    return CampaignRankingResponse(
        method="final_relevance_score x normalised single-seed IC spread",
        query=_query_info(q), component_weights={k: round(w, 6) for k, w in q.components.items()},
        min_score=req.min_score, top_n=req.top_n, total_matches=len(kept), excluded_below_threshold=n_below,
        scoring={"campaign_score": "final_relevance_score * sigma({v}) / max_v sigma({v})",
                 "spread_simulations": state.analytics.spread_meta},
        items=items, capabilities=_caps(state),
        message=None if kept else (_empty_message(q) if n_scored == 0 else "No creator passed min_score."))
