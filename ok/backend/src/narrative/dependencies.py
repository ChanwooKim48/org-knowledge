"""FastAPI dependency injection for the narrative module."""

from __future__ import annotations

from src.narrative.service import NarrativeService


def get_narrative_service() -> NarrativeService:
    """Provide a NarrativeService instance."""
    return NarrativeService()
