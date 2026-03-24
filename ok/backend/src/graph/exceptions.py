"""Domain-specific exceptions for the graph module."""

from __future__ import annotations


class EntityNotFoundError(Exception):
    """Raised when an entity is not found."""

    def __init__(self, detail: str = "Entity not found") -> None:
        self.detail = detail
        super().__init__(detail)
