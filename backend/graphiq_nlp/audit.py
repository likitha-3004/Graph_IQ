"""
Inventory of genuine text in the loaded dataset.

Semantic similarity needs descriptive text per creator; sentiment needs text
written by people at interaction level (posts, messages, comments, reviews).
This module looks at the actual node and edge columns and reports, per
category, whether such text exists. Numeric metrics (engagement_rate,
response_rate, ...) are never treated as text, and categorical labels
(industry, niche, platform, relationship_type) are labels, not text.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

import pandas as pd

# category -> (table, candidate column names)
CATEGORIES = {
    "influencer_profiles": ("nodes", ["bio", "description", "profile", "profile_text", "headline", "about", "summary"]),
    "posts": ("nodes", ["post_text", "posts", "caption", "captions", "content_text", "recent_posts"]),
    "interaction_messages": ("edges", ["message", "messages", "message_text", "interaction_text", "text"]),
    "campaign_descriptions": ("campaigns", ["campaign_description", "brief"]),
    "comments": ("edges", ["comment", "comments", "comment_text"]),
    "reviews": ("edges", ["review", "reviews", "review_text"]),
    "industry_descriptions": ("taxonomy", ["industry_description", "niche_description"]),
}
INTERACTION_CATEGORIES = ("posts", "interaction_messages", "comments", "reviews")
PROFILE_CATEGORIES = ("influencer_profiles", "posts", "industry_descriptions")
_PLACEHOLDER = re.compile(r"^synthetic creator \d+$", re.I)


def _is_free_text(s: pd.Series) -> bool:
    s = s.dropna().astype(str)
    if s.empty:
        return False
    words = s.str.split().str.len()
    return bool(words.mean() >= 5 and s.nunique() / len(s) > 0.5)


def classify_columns(df: pd.DataFrame) -> Dict[str, str]:
    out = {}
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_bool_dtype(s):
            out[c] = "boolean"
        elif pd.api.types.is_numeric_dtype(s):
            out[c] = "numeric metric (not text)"
        else:
            vals = s.dropna().astype(str)
            if len(vals) and vals.map(lambda x: bool(_PLACEHOLDER.match(x))).all():
                out[c] = "placeholder name (synthetic, no content)"
            elif len(vals) and vals.nunique() == len(vals) and not _is_free_text(s):
                out[c] = "identifier"
            elif vals.nunique() <= 100:
                out[c] = f"categorical label ({vals.nunique()} distinct values)"
            elif _is_free_text(s):
                out[c] = "free text"
            else:
                out[c] = "short string"
    return out


def text_inventory(nodes: pd.DataFrame, edges: pd.DataFrame) -> List[dict]:
    tables = {"nodes": nodes, "edges": edges}
    rows = []
    for cat, (table, candidates) in CATEGORIES.items():
        df = tables.get(table)
        found: Optional[str] = None
        if df is not None:
            for c in candidates:
                if c in df.columns and _is_free_text(df[c]):
                    found = f"{table}.{c}"
                    break
        if found:
            detail = f"free text found in {found}"
        elif table == "campaigns":
            detail = ("the dataset stores no campaigns; a description supplied in the request is matched "
                      "against the vocabulary, not stored or embedded")
        elif table == "taxonomy":
            detail = "industries and niches are bare labels; the dataset holds no descriptions of them"
        else:
            detail = f"no free-text column in {table} (checked: {', '.join(candidates)})"
        rows.append({"category": cat, "available": bool(found), "source": found, "detail": detail})
    return rows


def capabilities(inventory: List[dict], embedding_model: Optional[str] = None) -> Dict[str, dict]:
    have = {r["category"] for r in inventory if r["available"]}
    profile_text = [c for c in PROFILE_CATEGORIES if c in have]
    interaction_text = [c for c in INTERACTION_CATEGORIES if c in have]
    if not profile_text:
        sem = {"available": False, "reason": "No descriptive creator text (bios, posts or niche descriptions) exists "
                                             "in the dataset, so there is nothing to embed. Relevance uses exact "
                                             "taxonomy and keyword matching only."}
    elif not embedding_model:
        sem = {"available": False, "reason": f"Text exists ({', '.join(profile_text)}) but no embedding model is "
                                             "configured."}
    else:
        sem = {"available": True, "reason": f"{embedding_model} over {', '.join(profile_text)}"}
    if not interaction_text:
        sent = {"available": False, "reason": "The dataset contains no posts, messages, comments or reviews. "
                                              "Sentiment cannot be measured from engagement or response-rate "
                                              "numbers, so none is reported."}
    else:
        sent = {"available": False, "reason": f"Interaction text exists ({', '.join(interaction_text)}) but no "
                                              "sentiment model is configured."}
    return {
        "keyword_relevance": {"available": True, "reason": "Taxonomy matching over each creator's niche and "
                                                           "industry labels with a configurable B2B vocabulary."},
        "semantic_similarity": sem,
        "sentiment": sent,
    }
