from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.models import OrgScopedBase

if TYPE_CHECKING:
    from src.graph.models import EntitySource


class SourceType(enum.StrEnum):
    slack = "slack"
    email = "email"
    email_google = "email_google"
    email_microsoft = "email_microsoft"
    google_drive = "google_drive"
    confluence = "confluence"
    upload = "upload"


class ProcessingStatus(enum.StrEnum):
    queued = "queued"
    extracting_entities = "extracting_entities"
    generating_embeddings = "generating_embeddings"
    completed = "completed"
    failed = "failed"


class IngestionSource(OrgScopedBase):
    __tablename__ = "ingestion_sources"

    source_type: Mapped[SourceType] = mapped_column(nullable=False)
    source_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    processing_status: Mapped[str] = mapped_column(
        Text, default=ProcessingStatus.queued, server_default="queued", nullable=False
    )
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)  # type: ignore[type-arg]

    # Relationships
    entity_sources: Mapped[list[EntitySource]] = relationship(back_populates="ingestion_source")

    __table_args__ = (
        Index("idx_ingestion_sources_org_id_processed", "org_id", "processed"),
    )
