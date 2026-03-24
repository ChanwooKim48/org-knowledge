"""SQLAlchemy ORM models for the narrative module."""

from __future__ import annotations

from pgvector.sqlalchemy import Vector  # type: ignore[import-untyped]
from sqlalchemy import ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import OrgScopedBase


class Query(OrgScopedBase):
    """Stores user Q&A queries with embeddings for caching/history."""

    __tablename__ = "queries"

    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id"), nullable=False)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1536), nullable=True)
    thread_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("queries.id"), nullable=True
    )
    response_mode: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="standard"
    )

    __table_args__ = (
        Index("idx_queries_org_id", "org_id"),
        Index("idx_queries_org_id_user_id", "org_id", "user_id"),
        Index("idx_queries_org_id_created_at", "org_id", "created_at"),
        Index("idx_queries_thread_id", "thread_id"),
        Index("idx_queries_org_thread_created", "org_id", "thread_id", "created_at"),
    )


class NarrativeResponse(OrgScopedBase):
    """Stores generated narrative responses with source references."""

    __tablename__ = "narrative_responses"

    query_id: Mapped[str] = mapped_column(Text, ForeignKey("queries.id"), nullable=False)
    narrative_text: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # type: ignore[type-arg]
    # JSONB array: [{"ingestion_source_id": "...", "citation_number": 1, "snippet": "..."}]
    entities_referenced: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # type: ignore[type-arg]
    # JSONB array: [{"entity_id": "...", "name": "...", "entity_type": "..."}]
    share_token: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)

    __table_args__ = (
        Index("idx_narrative_responses_org_id", "org_id"),
        Index("idx_narrative_responses_query_id", "query_id"),
    )
