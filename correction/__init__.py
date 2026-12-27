"""Correcteur orthographique français hors-ligne (suggestions + autocorrection)."""

from correction.engine import (
    AUTOCORRECT_MAP,
    CorrectionEvent,
    Replacement,
    SuggestionEngine,
    adapt_case,
    damerau_levenshtein,
)
from correction.lexicon import CompositeLexicon, Lexicon, PersonalLexicon, fold

__all__ = [
    "AUTOCORRECT_MAP",
    "CompositeLexicon",
    "CorrectionEvent",
    "Lexicon",
    "PersonalLexicon",
    "Replacement",
    "SuggestionEngine",
    "adapt_case",
    "damerau_levenshtein",
    "fold",
]
