"""Column schema for the GraphIQ node and edge CSVs (schema 2.x)."""
from __future__ import annotations

NODE_FILE = "b2b_nodes.csv"
EDGE_FILE = "b2b_edges.csv"
METADATA_FILE = "dataset_metadata.json"

# Column -> pandas dtype used when reading the CSV.
NODE_COLUMNS = {
    "influencer_id": "string",
    "influencer_name": "string",
    "industry": "string",
    "niche": "string",
    "platform": "string",
    "followers": "int64",
    "engagement_rate": "float64",
    "growth_percentage": "float64",
    "activity_reach": "int64",
    "post_count": "int64",
    "years_active": "int64",
    "cost_quote": "float64",
    "account_active": "bool",
}

EDGE_COLUMNS = {
    "source": "string",
    "target": "string",
    "interaction_frequency": "float64",
    "interaction_count": "int64",
    "collaboration_count": "int64",
    "response_rate": "float64",
    "relationship_duration": "int64",
    "relationship_type": "string",
    "last_interaction": "int64",
    "audience_overlap": "float64",
    "influence_probability": "float64",
}

# Attribute aliases the existing algorithms in main.py read (schema 1.x names).
# The graph builder adds them so the optimizers keep working unchanged until
# they are migrated to the schema 2.x names.
NODE_ALIASES = {
    "cost": "cost_quote",
    "engagement": "engagement_rate",
    "active": "account_active",
    "growth": "growth_percentage",
}
EDGE_ALIASES = {
    "weight": "influence_probability",
    "overlap": "audience_overlap",
    "interaction_freq": "interaction_frequency",
}
