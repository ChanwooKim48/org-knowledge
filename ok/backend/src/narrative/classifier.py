"""Query complexity classifier for adaptive response depth."""

from __future__ import annotations

import re
from typing import Literal

ResponseMode = Literal["quick", "standard", "deep"]

# Patterns for quick lookups: who/what/when/where questions
QUICK_PATTERNS = re.compile(r"^(who|what|when|where)\b", re.IGNORECASE)

# Patterns suggesting deep analysis: why/how/trace/compare etc.
DEEP_PATTERNS = re.compile(
    r"\b(why|how|timeline|history|trace|explain|analyze|compare|evolution|journey|restructure|reasoning)\b",
    re.IGNORECASE,
)

# Mode parameters for graph traversal and LLM generation
MODE_PARAMS: dict[str, dict[str, int]] = {
    "quick": {"top_k": 10, "max_hops": 1, "max_tokens": 512},
    "standard": {"top_k": 25, "max_hops": 2, "max_tokens": 2048},
    "deep": {"top_k": 50, "max_hops": 3, "max_tokens": 4096},
}


def classify_query_complexity(query_text: str) -> ResponseMode:
    """Classify query complexity using heuristics (no LLM call).

    Returns 'quick', 'standard', or 'deep' based on query structure.
    """
    words = query_text.split()
    word_count = len(words)

    # Short factual questions -> quick
    if QUICK_PATTERNS.match(query_text) and word_count < 15:
        return "quick"

    # Complex analysis questions or long queries -> deep
    if DEEP_PATTERNS.search(query_text) or word_count > 20:
        return "deep"

    return "standard"


def get_mode_params(mode: ResponseMode) -> dict[str, int]:
    """Return traversal/generation parameters for a response mode."""
    return MODE_PARAMS[mode]


def resolve_response_mode(
    explicit_mode: str | None,
    query_text: str,
) -> ResponseMode:
    """Resolve the response mode: use explicit if provided, else auto-classify."""
    if explicit_mode in ("quick", "standard", "deep"):
        return explicit_mode  # type: ignore[return-value]
    return classify_query_complexity(query_text)
