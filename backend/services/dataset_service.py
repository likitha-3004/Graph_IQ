"""Dataset metadata, validation report, network statistics and taxonomy."""
from __future__ import annotations

from graphiq_data.config import B2B_TAXONOMY, PLATFORMS
from models.responses import (
    DatasetMetadataResponse,
    GraphStatsResponse,
    TaxonomyResponse,
    ValidationReportResponse,
)
from state import AppState


def metadata(state: AppState) -> DatasetMetadataResponse:
    return DatasetMetadataResponse(**state.bundle.metadata())


def validation(state: AppState) -> ValidationReportResponse:
    return ValidationReportResponse(**state.bundle.validation.to_dict())


def graph_stats(state: AppState) -> GraphStatsResponse:
    s = state.bundle.stats
    keys = GraphStatsResponse.model_fields.keys() - {"dataset_version"}
    return GraphStatsResponse(dataset_version=state.bundle.dataset_version, **{k: s[k] for k in keys})


def taxonomy(state: AppState) -> TaxonomyResponse:
    present = set(state.bundle.nodes["niche"].unique())
    niches = sorted(n for ns in B2B_TAXONOMY.values() for n in ns if n in present)
    industries = sorted(i for i in B2B_TAXONOMY if any(n in present for n in B2B_TAXONOMY[i]))
    return TaxonomyResponse(niches=niches, industries=industries,
                            platforms=sorted(set(state.bundle.nodes["platform"].unique()) & set(PLATFORMS)),
                            industry_niches={i: [n for n in B2B_TAXONOMY[i] if n in present] for i in industries})


def _active(v):
    if v is None:
        return None
    v = v.strip().lower()
    return None if v in ("", "all", "all categories", "none", "all niches", "all communities") else v


def check_filters(state: AppState, niche, industry) -> None:
    """A filter must match at least one known niche / industry (substring, case-insensitive)."""
    from .errors import InvalidInput

    tax = taxonomy(state)
    n, i = _active(niche), _active(industry)
    if n and not any(n in x.lower() for x in tax.niches):
        raise InvalidInput(f"Unknown niche filter '{niche}'. Known niches: {tax.niches}")
    if i and not any(i in x.lower() for x in tax.industries):
        raise InvalidInput(f"Unknown industry filter '{industry}'. Known industries: {tax.industries}")
