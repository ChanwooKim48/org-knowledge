"""Pydantic schemas for entity extraction I/O."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from src.graph.models import EntityType


class ExtractedEntity(BaseModel):
    """An entity extracted from source content by the LLM."""

    name: str
    entity_type: EntityType
    description: str | None = None
    properties: dict | None = None  # type: ignore[type-arg]
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class ExtractedRelationship(BaseModel):
    """A relationship between entities extracted by the LLM."""

    source_entity: str
    target_entity: str
    relationship_type: str
    properties: dict | None = None  # type: ignore[type-arg]
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class ExtractionResult(BaseModel):
    """Result of entity extraction from a single ingestion source."""

    entities: list[ExtractedEntity]
    relationships: list[ExtractedRelationship]
    source_id: str
    entities_stored: int = 0
    relationships_stored: int = 0


class ResolutionCandidate(BaseModel):
    """A scored candidate duplicate pair identified during entity resolution."""

    entity_a_id: str
    entity_b_id: str
    entity_a_name: str
    entity_b_name: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    match_reasons: list[str]


class MergeResult(BaseModel):
    """Result of merging two duplicate entities."""

    canonical_entity_id: str
    merged_entity_id: str
    relationships_transferred: int = 0
    sources_transferred: int = 0


class ResolutionResult(BaseModel):
    """Result of a full entity resolution run for an organization."""

    org_id: str
    candidates_found: int = 0
    auto_merged: int = 0
    flagged_for_review: int = 0
    skipped: int = 0
    merge_results: list[MergeResult] = Field(default_factory=list)


# --- Entity Detail Schemas (Story 3.4) ---


class ConnectedEntity(BaseModel):
    """An entity connected via a relationship."""

    entity_id: str
    name: str
    entity_type: str
    relationship_type: str


class RelatedNarrative(BaseModel):
    """A narrative that references this entity."""

    query_id: str
    query_text: str
    created_at: datetime


class EntityDetailResponse(BaseModel):
    """Full entity details with connections and related narratives."""

    entity_id: str
    name: str
    entity_type: str
    description: str | None = None
    connected_entities: list[ConnectedEntity] = Field(default_factory=list)
    related_narratives: list[RelatedNarrative] = Field(default_factory=list)


# --- Graph Overview Schemas ---


class GraphNodeSource(BaseModel):
    """A source document linked to a graph node."""

    source_id: str
    filename: str | None = None


class GraphNode(BaseModel):
    """A node in the graph overview."""

    id: str
    name: str
    entity_type: str
    description: str | None = None
    sources: list[GraphNodeSource] = Field(default_factory=list)


class GraphEdge(BaseModel):
    """An edge in the graph overview."""

    id: str
    source: str
    target: str
    relationship_type: str


class GraphOverviewResponse(BaseModel):
    """Full graph for an organization (capped for visualization)."""

    nodes: list[GraphNode]
    edges: list[GraphEdge]
    total_entities: int
    total_relationships: int
