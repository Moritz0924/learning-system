from __future__ import annotations

import re

from .domain import QueryAnalysis
from .teaching_terms_v1 import TEACHING_TERMS


_TOKEN_PATTERN = re.compile(r"[\w.:-]+", re.UNICODE)
_EXACT_TERM_PATTERN = re.compile(
    r"(?<![\w])(?:"
    r"[A-Za-z_][A-Za-z0-9_.:-]*(?=\(\))"
    r"|HTTP(?:[- ]\d{3})"
    r"|\d+(?:\.\d+){1,}"
    r"|E\d{3,}"
    r"|[A-Z][A-Za-z0-9]*(?:Error|Exception|Failure)"
    r"|[A-Z][A-Z0-9]*(?:[_-][A-Z0-9]+)+"
    r"|[A-Za-z][A-Za-z0-9_]*\.[A-Za-z0-9_.]+"
    r")(?:\(\))?(?![\w])"
)
_ASCII_EXACT_TERM_PATTERN = re.compile(_EXACT_TERM_PATTERN.pattern, re.ASCII)
_TEACHING_PATTERN = re.compile(
    "|".join(
        rf"(?<![a-z0-9_]){re.escape(term)}(?![a-z0-9_])" if term.isascii() else re.escape(term)
        for term in sorted(TEACHING_TERMS, key=lambda term: (-len(term), term))
    ),
    re.IGNORECASE | re.ASCII,
)
MAX_TEACHING_TERMS = 8


def extract_teaching_terms(query: str) -> tuple[str, ...]:
    """Scan left to right, preferring the longest term starting at each position."""
    terms: dict[str, None] = {}
    for match in _TEACHING_PATTERN.finditer(query):
        terms[match.group().lower()] = None
        if len(terms) == MAX_TEACHING_TERMS:
            break
    return tuple(terms)


class QueryAnalyzer:
    def analyze(self, query: str, *, ascii_identifier_boundaries: bool = False) -> QueryAnalysis:
        normalized = " ".join(query.split())
        if not normalized:
            raise ValueError("retrieval query is required")
        pattern = _ASCII_EXACT_TERM_PATTERN if ascii_identifier_boundaries else _EXACT_TERM_PATTERN
        exact_terms = tuple(dict.fromkeys(match.group(0).removesuffix("()") for match in pattern.finditer(normalized)))
        return QueryAnalysis(
            original_query=query.strip(),
            normalized_query=normalized,
            tokens=tuple(match.group(0) for match in _TOKEN_PATTERN.finditer(normalized)),
            exact_terms=exact_terms,
        )
