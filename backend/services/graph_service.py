"""Topology views: network sample, ego graph, community subgraph, neighbours, edge details."""
from __future__ import annotations

from typing import Optional

from models.responses import (
    CommunitySubgraphResponse,
    EdgeDetailsResponse,
    EgoResponse,
    NeighborsResponse,
    SampleResponse,
)
from state import AppState

from .analytics_service import require_node
from .dataset_service import check_filters
from .errors import InvalidInput, NotFound


def sample(state: AppState, max_nodes: int, hubs: int, rank_by: str, community_id: Optional[int],
           industry: Optional[str], niche: Optional[str]) -> SampleResponse:
    check_filters(state, niche, industry)
    a = state.analytics
    if community_id is not None and community_id not in a.community_info:
        raise InvalidInput(f"Unknown community_id {community_id}.")
    try:
        out = a.sample(hubs, max_nodes, rank_by, True, industry, niche, community_id)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from exc
    G = state.bundle.graph
    return SampleResponse(**out, total_graph_nodes=G.number_of_nodes(), total_graph_edges=G.number_of_edges())


def ego(state: AppState, node_id: str, radius: int, max_nodes: int, direction: str) -> EgoResponse:
    require_node(state, node_id)
    a = state.analytics
    out = a.ego(node_id, radius, max_nodes, direction)
    out["center"] = {"dataset_version": a.dataset_version, "config_hash": a.cfg.config_hash, **out["center"]}
    G = state.bundle.graph
    return EgoResponse(**out, center_node=node_id,
                       total_neighbors=len(set(G.predecessors(node_id)) | set(G.successors(node_id))))


def community_subgraph(state: AppState, community_id: int, max_nodes: int) -> CommunitySubgraphResponse:
    a = state.analytics
    if community_id not in a.community_info:
        raise NotFound(f"Community {community_id} not found.")
    return CommunitySubgraphResponse(**a.community_subgraph(community_id, max_nodes))


def neighbors(state: AppState, node_id: str, direction: str, page: int, page_size: int) -> NeighborsResponse:
    require_node(state, node_id)
    return NeighborsResponse(**state.analytics.neighbors(node_id, direction, page, page_size))


def edge_details(state: AppState, source: str, target: str) -> EdgeDetailsResponse:
    require_node(state, source)
    require_node(state, target)
    a = state.analytics
    if not a.has_edge(source, target):
        raise NotFound(f"No edge {source} -> {target}.")
    rev = a.edge_record(target, source) if a.has_edge(target, source) else None
    return EdgeDetailsResponse(dataset_version=a.dataset_version, edge=a.edge_record(source, target),
                               reverse_edge=rev, source=a.node_summary(source), target=a.node_summary(target))
