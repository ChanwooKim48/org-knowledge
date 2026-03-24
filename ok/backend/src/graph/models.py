from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector  # type: ignore[import-untyped]
from sqlalchemy import DateTime, Float, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.models import OrgScopedBase

if TYPE_CHECKING:
    from src.ingestion.models import IngestionSource


class EntityType(enum.StrEnum):
    person = "person"
    project = "project"
    decision = "decision"
    event = "event"


class Entity(OrgScopedBase):
    __tablename__ = "entities"

    entity_type: Mapped[EntityType] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    properties: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # type: ignore[type-arg]
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1536), nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merged_into_id: Mapped[str | None] = mapped_column(Text, ForeignKey("entities.id"), nullable=True)

    # Relationships
    source_relationships: Mapped[list[Relationship]] = relationship(
        back_populates="source_entity",
        foreign_keys="Relationship.source_entity_id",
    )
    target_relationships: Mapped[list[Relationship]] = relationship(
        back_populates="target_entity",
        foreign_keys="Relationship.target_entity_id",
    )
    entity_sources: Mapped[list[EntitySource]] = relationship(back_populates="entity")
    merged_into: Mapped[Entity | None] = relationship(
        remote_side="Entity.id",
        foreign_keys=[merged_into_id],
    )

    __table_args__ = (Index("idx_entities_org_id_entity_type", "org_id", "entity_type"),)


class Relationship(OrgScopedBase):
    __tablename__ = "relationships"

    source_entity_id: Mapped[str] = mapped_column(Text, ForeignKey("entities.id"), nullable=False)
    target_entity_id: Mapped[str] = mapped_column(Text, ForeignKey("entities.id"), nullable=False)
    relationship_type: Mapped[str] = mapped_column(Text, nullable=False)
    properties: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # type: ignore[type-arg]
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Relationships
    source_entity: Mapped[Entity] = relationship(
        back_populates="source_relationships",
        foreign_keys=[source_entity_id],
    )
    target_entity: Mapped[Entity] = relationship(
        back_populates="target_relationships",
        foreign_keys=[target_entity_id],
    )

    __table_args__ = (
        Index("idx_relationships_org_id_source", "org_id", "source_entity_id"),
        Index("idx_relationships_org_id_target", "org_id", "target_entity_id"),
    )


class EntitySource(OrgScopedBase):
    __tablename__ = "entity_sources"

    entity_id: Mapped[str] = mapped_column(Text, ForeignKey("entities.id"), nullable=False)
    ingestion_source_id: Mapped[str] = mapped_column(Text, ForeignKey("ingestion_sources.id"), nullable=False)

    # Relationships
    entity: Mapped[Entity] = relationship(back_populates="entity_sources")
    ingestion_source: Mapped[IngestionSource] = relationship(back_populates="entity_sources")

    __table_args__ = (
        Index("idx_entity_sources_entity_id", "entity_id"),
        Index("idx_entity_sources_ingestion_source_id", "ingestion_source_id"),
    )


class PendingResolution(OrgScopedBase):
    __tablename__ = "pending_resolutions"

    entity_a_id: Mapped[str] = mapped_column(Text, ForeignKey("entities.id"), nullable=False)
    entity_b_id: Mapped[str] = mapped_column(Text, ForeignKey("entities.id"), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(Text, server_default="pending", nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # Relationships
    entity_a: Mapped[Entity] = relationship(foreign_keys=[entity_a_id])
    entity_b: Mapped[Entity] = relationship(foreign_keys=[entity_b_id])
