"""Dashboard summary: one call with dataset, network, top creators, communities and optimizers."""
from __future__ import annotations

from models.responses import CommunitySummary, DashboardResponse, NodeSummary
from state import AppState

from . import dataset_service, optimization_service


def summary(state: AppState, top: int = 10) -> DashboardResponse:
    a = state.analytics
    stats = state.bundle.stats
    ranking = a.ranking("influence_score", "desc", 1, top, True, None, None, None, None)
    comms = a.communities(1, 5)
    return DashboardResponse(
        dataset=dataset_service.metadata(state),
        network={**{k: stats[k] for k in ("num_nodes", "num_edges", "density", "reciprocity", "isolated_nodes",
                                          "weakly_connected_components", "strongly_connected_components",
                                          "edge_probability")},
                 "active_nodes": sum(1 for v in a.nodes if a.G.nodes[v].get("account_active", False))},
        top_influencers=[NodeSummary(**{k: v for k, v in it.items() if k in NodeSummary.model_fields})
                         for it in ranking["items"]],
        communities={"count": comms["count"], "modularity": comms["modularity"],
                     "distribution": comms["distribution"]},
        top_communities=[CommunitySummary(**c) for c in comms["items"]],
        optimizers=optimization_service.optimizers(),
        analytics={"config_hash": a.cfg.config_hash, "computed_at": a.computed_at,
                   "score_weights": a.cfg.score_weights,
                   "influence_score_type": "heuristic centrality score (not propagation spread)"},
    )
