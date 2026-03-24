"""Domain-specific exceptions for the narrative module."""

from __future__ import annotations


class NarrativeGenerationError(Exception):
    """Raised when narrative generation via LLM fails."""

    def __init__(self, detail: str = "Failed to generate narrative response") -> None:
        self.detail = detail
        super().__init__(detail)


class RetrievalError(Exception):
    """Raised when entity graph retrieval fails."""

    def __init__(self, detail: str = "Failed to retrieve context from entity graph") -> None:
        self.detail = detail
        super().__init__(detail)


class NarrativeNotFoundError(Exception):
    """Raised when a narrative response is not found."""

    def __init__(self, detail: str = "Narrative response not found") -> None:
        self.detail = detail
        super().__init__(detail)


class RateLimitExceededError(Exception):
    """Raised when Q&A rate limit is exceeded for an organization."""

    def __init__(self) -> None:
        self.detail = "Q&A rate limit exceeded. Please wait before asking another question."
        super().__init__(self.detail)
