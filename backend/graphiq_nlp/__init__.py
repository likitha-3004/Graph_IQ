"""GraphIQ campaign relevance: taxonomy/keyword matching with honest capability reporting."""
from .audit import capabilities, classify_columns, text_inventory
from .relevance import Match, ParsedQuery, ProfileScore, QueryError, RelevanceEngine
from .vocabulary import DEFAULT_PATH, Vocabulary, VocabularyError, coverage_problems, load_vocabulary

__all__ = [
    "capabilities", "classify_columns", "text_inventory",
    "Match", "ParsedQuery", "ProfileScore", "QueryError", "RelevanceEngine",
    "DEFAULT_PATH", "Vocabulary", "VocabularyError", "coverage_problems", "load_vocabulary",
]
