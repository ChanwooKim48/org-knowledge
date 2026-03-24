"""Pydantic request/response models for the narrative module."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class NarrativeQueryRequest(BaseModel):
    """Request body for submitting a Q&A query."""

    query_text: str = Field(
        min_length=1,
        max_length=10000,
        description="Natural language question about organizational knowledge",
    )
    response_mode: Literal["quick", "standard", "deep"] | None = Field(
        default=None,
        description=(
            "Controls response depth. 'quick' for concise, "
            "'standard' for balanced, 'deep' for comprehensive. Auto-classified if omitted."
        ),
    )
    thread_id: str | None = Field(
        default=None,
        description="ID of the query thread for conversational follow-ups. Omit for new conversations.",
    )


class SourceReference(BaseModel):
    """A source citation referenced in a narrative response."""

    ingestion_source_id: str
    citation_number: int
    snippet: str
    source_type: str | None = None
    title: str | None = None


class EntityReference(BaseModel):
    """An entity referenced in a narrative response."""

    entity_id: str
    name: str
    entity_type: str


class NarrativeQueryResponse(BaseModel):
    """Response metadata for a completed narrative query (non-streaming)."""

    query_id: str
    narrative_response_id: str
    narrative_text: str
    sources: list[SourceReference]
    entities_referenced: list[EntityReference]
    created_at: datetime

    model_config = {"from_attributes": True}


class SourceMetadata(BaseModel):
    """Enriched source metadata for narrative source attribution."""

    citation_number: int
    source_type: str
    title: str
    people: list[str]
    date: datetime
    snippet: str
    ingestion_source_id: str


class EntityReferenceDetail(BaseModel):
    """Entity reference with description for narrative metadata."""

    entity_id: str
    name: str
    entity_type: str
    description: str | None = None


class NarrativeMetadataResponse(BaseModel):
    """Enriched source and entity metadata for a narrative response."""

    sources: list[SourceMetadata]
    entities: list[EntityReferenceDetail]


class QueryHistoryItem(BaseModel):
    """A single Q&A thread entry in the query history list."""

    id: str
    query_text: str
    created_at: str  # ISO 8601
    source_count: int
    narrative_preview: str
    thread_id: str
    response_mode: str


class QueryHistoryResponse(BaseModel):
    """Cursor-based paginated response for query history."""

    items: list[QueryHistoryItem]
    next_cursor: str | None
    has_more: bool


class ShareNarrativeResponse(BaseModel):
    """Response after creating a shareable link for a narrative."""

    share_url: str


class ThreadQueryItem(BaseModel):
    """A single Q&A pair within a thread."""

    id: str
    query_text: str
    created_at: str  # ISO 8601
    response_mode: str
    narrative: NarrativeQueryResponse


class ThreadDetailResponse(BaseModel):
    """Full detail of a Q&A thread with all exchanges."""

    thread_id: str
    queries: list[ThreadQueryItem]


class ProblemDetail(BaseModel):
    """RFC 7807 Problem Details error response."""

    type: str
    title: str
    status: int
    detail: str
