"""Pydantic request/response models for the ingestion module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    """Response for successful document upload."""

    ingestion_source_id: str = Field(description="CUID2 ID of the created ingestion source record")


class UploadedDocumentItem(BaseModel):
    """A single uploaded document in the list."""

    id: str
    filename: str | None = None
    content_type: str | None = None
    file_size_bytes: int | None = None
    processed: bool
    processing_status: str = "queued"
    extraction_error: str | None = None
    entity_count: int = 0
    created_at: datetime


class UploadedDocumentsResponse(BaseModel):
    """List of uploaded documents for the current org."""

    items: list[UploadedDocumentItem]
    total: int


class ProblemDetail(BaseModel):
    """RFC 7807 Problem Details error response."""

    type: str
    title: str
    status: int
    detail: str
