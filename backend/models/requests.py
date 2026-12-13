"""
Request models. Every body rejects unknown fields and out-of-range values
with HTTP 422; nothing is silently replaced by a default.
"""
from __future__ import annotations

import re
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from config import MAX_BUDGET_INR, MAX_KEYWORDS, MAX_SAMPLE_SIZE, MAX_SIMULATIONS, MIN_SIMULATIONS

AlgorithmKey = Literal["blii", "greedy", "celf", "celf_pp", "community", "prefilter_celf", "growth_recency"]
ALGORITHM_KEYS: List[str] = ["blii", "greedy", "celf", "celf_pp", "community", "prefilter_celf", "growth_recency"]

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


# ── auth ──────────────────────────────────────────────────────────────────
def check_password(password: str, username: Optional[str] = None) -> str:
    """Password policy shared by registration, password changes and the admin CLI."""
    if len(password.encode("utf-8")) > 72:
        raise ValueError("password must be at most 72 bytes in UTF-8 (bcrypt limit)")
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    if password.strip() != password or not password.strip():
        raise ValueError("password must not start or end with whitespace")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("password must contain at least one letter and one digit")
    if username and username.lower() in password.lower():
        raise ValueError("password must not contain the username")
    return password


class RegisterRequest(RequestModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=False)

    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.\-]+$")
    password: str = Field(min_length=8, max_length=72,
                          description="8-72 characters and at most 72 bytes in UTF-8; a letter and a digit")
    email: str = Field(min_length=3, max_length=254, description="unique, case-insensitive")

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if not _EMAIL.match(v):
            raise ValueError("email is not a valid address")
        return v.lower()

    @model_validator(mode="after")
    def _password(self):
        check_password(self.password, self.username)
        return self


# ── optimization ──────────────────────────────────────────────────────────
class CampaignRequest(RequestModel):
    budget: float = Field(default=50000.0, gt=0, le=MAX_BUDGET_INR, description="INR, > 0 and <= 100,000,000")
    niche_filter: Optional[str] = Field(default=None, max_length=100,
                                        description="case-insensitive substring of a niche; '' or 'all' = no filter")
    industry_filter: Optional[str] = Field(default=None, max_length=100,
                                           description="case-insensitive substring of an industry")
    max_seeds: Optional[int] = Field(default=None, ge=1, le=5000, description="optional seed-count limit")
    candidate_fraction: float = Field(default=0.30, gt=0, le=1, description="shortlist size for prefilter_celf")
    community_allocation: Literal["size", "influence"] = "size"
    max_seeds_per_community: Optional[int] = Field(default=None, ge=1)
    max_budget_share_per_community: Optional[float] = Field(default=None, gt=0, le=1)
    reallocate_leftover: bool = True
    locked_seed_ids: List[str] = Field(default_factory=list, max_length=50,
                                       description="creators every portfolio must contain; paid from the budget")
    active_only: bool = Field(default=True, description="False also makes inactive accounts eligible")
    use_cache: bool = Field(default=True, description="false: skip the cached result and compute afresh (the fresh result replaces the cached one). Results are deterministic for identical inputs, so a cached and a fresh result are equal")

    @field_validator("locked_seed_ids")
    @classmethod
    def _locked(cls, v: List[str]) -> List[str]:
        out = [s.strip() for s in v]
        if any(not s for s in out):
            raise ValueError("locked seed ids must be non-empty strings")
        if len(set(out)) != len(out):
            raise ValueError("locked seed ids must be unique")
        return out


class CompareRequest(CampaignRequest):
    algorithms: Optional[List[AlgorithmKey]] = Field(default=None, min_length=1,
                                                     description="default: every optimizer")


# ── evaluation ────────────────────────────────────────────────────────────
SeedId = str


class MonteCarloRequest(RequestModel):
    seed_ids: List[SeedId] = Field(min_length=1, max_length=1000)
    num_simulations: int = Field(default=MAX_SIMULATIONS, ge=MIN_SIMULATIONS, le=MAX_SIMULATIONS)
    random_seed: int = Field(default=2026, ge=0, le=2**32 - 1)
    use_cache: bool = Field(default=True, description="false: skip the cached spread and recompute it. The same random_seed reproduces the same worlds; use a different random_seed for an independent experiment")

    @field_validator("seed_ids")
    @classmethod
    def _non_blank(cls, v: List[str]) -> List[str]:
        if any(not s.strip() for s in v):
            raise ValueError("seed ids must be non-empty strings")
        return [s.strip() for s in v]


class MarginalGainRequest(RequestModel):
    seed_ids: List[SeedId] = Field(default_factory=list, max_length=1000)
    candidate_id: str = Field(min_length=1, max_length=100)
    num_simulations: int = Field(default=MAX_SIMULATIONS, ge=MIN_SIMULATIONS, le=MAX_SIMULATIONS)
    random_seed: int = Field(default=2026, ge=0, le=2**32 - 1)
    use_cache: bool = Field(default=True, description="false: skip the cached spread and recompute it. The same random_seed reproduces the same worlds; use a different random_seed for an independent experiment")


# ── NLP (campaign relevance) ──────────────────────────────────────────────
TieBreak = Literal["expected_spread", "engagement_rate", "followers", "influencer_id"]


class CampaignRelevanceRequest(RequestModel):
    """Campaign brief. At least one of keywords, niches, industries, campaign_name,
    campaign_description or target_audience must carry content."""
    campaign_name: Optional[str] = Field(default=None, max_length=120)
    campaign_description: Optional[str] = Field(default=None, max_length=2000)
    industries: List[str] = Field(default_factory=list, max_length=7,
                                  description="industry names or aliases from /api/v1/nlp/capabilities")
    niches: List[str] = Field(default_factory=list, max_length=20, description="niche names or aliases")
    keywords: List[str] = Field(default_factory=list, max_length=MAX_KEYWORDS)
    target_audience: Optional[str] = Field(default=None, max_length=500)
    min_score: float = Field(default=0.0, ge=0, le=1,
                             description="creators with final_relevance_score below this are excluded")
    top_n: int = Field(default=20, ge=1, le=MAX_SAMPLE_SIZE)
    active_only: bool = True
    tie_break: TieBreak = Field(default="expected_spread",
                                description="orders creators with equal scores; never changes a score")

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v):
        out = [k.strip() for k in v]
        if any(not k for k in out):
            raise ValueError("keywords must be non-empty strings")
        if any(len(k) > 50 for k in out):
            raise ValueError("keywords must be at most 50 characters")
        return out

    @field_validator("industries", "niches")
    @classmethod
    def _labels(cls, v):
        out = [k.strip() for k in v]
        if any(len(k) > 80 for k in out):
            raise ValueError("labels must be at most 80 characters")
        return out

    @model_validator(mode="after")
    def _not_empty(self):
        text = any((t or "").strip() for t in (self.campaign_name, self.campaign_description, self.target_audience))
        labels = any(k and k.lower() != "all" for k in self.industries + self.niches)
        if not (self.keywords or labels or text):
            raise ValueError("provide at least one keyword, niche, industry, campaign name, description or audience")
        return self


# ── campaigns (Phase 10) ────────────────────────────────────────────────────
def _clean_keywords(v: List[str]) -> List[str]:
    out = [k.strip() for k in v]
    if any(not k for k in out):
        raise ValueError("keywords must be non-empty strings")
    if any(len(k) > 50 for k in out):
        raise ValueError("keywords must be at most 50 characters")
    if len({k.lower() for k in out}) != len(out):
        raise ValueError("keywords must be unique")
    return out


class CampaignConfigFields(RequestModel):
    """Saved optimisation settings of a campaign (the budget lives on the campaign itself)."""
    niche_filter: Optional[str] = Field(default=None, max_length=100)
    industry_filter: Optional[str] = Field(default=None, max_length=100)
    max_seeds: Optional[int] = Field(default=None, ge=1, le=5000)
    active_only: bool = True
    locked_seed_ids: List[str] = Field(default_factory=list, max_length=50)
    keywords: List[str] = Field(default_factory=list, max_length=MAX_KEYWORDS)
    algorithm: AlgorithmKey = "celf"

    @field_validator("locked_seed_ids")
    @classmethod
    def _locked(cls, v: List[str]) -> List[str]:
        return CampaignRequest._locked.__func__(cls, v)

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v: List[str]) -> List[str]:
        return _clean_keywords(v)


class CampaignCreateRequest(CampaignConfigFields):
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    budget: float = Field(gt=0, le=MAX_BUDGET_INR, description="INR, > 0 and <= 100,000,000")


class CampaignUpdateRequest(RequestModel):
    """Partial update: only the fields present are changed."""
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    budget: Optional[float] = Field(default=None, gt=0, le=MAX_BUDGET_INR)
    niche_filter: Optional[str] = Field(default=None, max_length=100)
    industry_filter: Optional[str] = Field(default=None, max_length=100)
    max_seeds: Optional[int] = Field(default=None, ge=1, le=5000)
    active_only: Optional[bool] = None
    locked_seed_ids: Optional[List[str]] = Field(default=None, max_length=50)
    keywords: Optional[List[str]] = Field(default=None, max_length=MAX_KEYWORDS)
    algorithm: Optional[AlgorithmKey] = None

    @field_validator("locked_seed_ids")
    @classmethod
    def _locked(cls, v):
        return None if v is None else CampaignRequest._locked.__func__(cls, v)

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v):
        return None if v is None else _clean_keywords(v)


class CampaignOptimizeRequest(RequestModel):
    algorithm: Optional[AlgorithmKey] = Field(default=None, description="default: the campaign's saved algorithm")


class CampaignSimulateRequest(RequestModel):
    seed_ids: Optional[List[str]] = Field(default=None, min_length=1, max_length=1000,
                                          description="default: the campaign's selected portfolio")
    num_simulations: int = Field(default=500, ge=10, le=500)
    random_seed: int = Field(default=2026, ge=0, le=2**32 - 1)


class CampaignPortfolioRequest(RequestModel):
    """Select the portfolio from one of the campaign's optimisation runs, or give the seed ids."""
    run_id: Optional[str] = Field(default=None, max_length=64)
    seed_ids: Optional[List[str]] = Field(default=None, min_length=1, max_length=1000)

    @model_validator(mode="after")
    def _one(self):
        if (self.run_id is None) == (self.seed_ids is None):
            raise ValueError("give exactly one of run_id or seed_ids")
        if self.seed_ids is not None and len(set(self.seed_ids)) != len(self.seed_ids):
            raise ValueError("seed ids must be unique")
        return self


class CampaignCompareRequest(RequestModel):
    algorithms: Optional[List[AlgorithmKey]] = Field(default=None, min_length=1)


# ── cache administration ──────────────────────────────────────────────────
class CacheInvalidateRequest(RequestModel):
    scope: Literal["optimizer", "spread", "all"] = Field(
        default="all", description="optimizer: portfolio/comparison results; spread: Monte Carlo results; all: both")
