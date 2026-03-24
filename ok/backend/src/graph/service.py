"""Graph service for entity and relationship persistence."""

from __future__ import annotations

from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.graph.embeddings import EmbeddingService
from src.graph.models import Entity, EntitySource, EntityType, Relationship
from src.graph.schemas import (
    ConnectedEntity,
    EntityDetailResponse,
    ExtractedEntity,
    ExtractedRelationship,
    RelatedNarrative,
)

logger = structlog.get_logger()


class GraphService:
    """Persist extracted entities and relationships to the knowledge graph."""

    def __init__(self, embedding_service: EmbeddingService | None = None) -> None:
        self._embedding_service = embedding_service or EmbeddingService()

    async def store_extracted_entities(
        self,
        session: AsyncSession,
        org_id: str,
        entities_data: list[ExtractedEntity],
        ingestion_source_id: str,
    ) -> tuple[list[Entity], dict[str, str]]:
        """Store extracted entities with embeddings and create entity_source junction records.

        Returns:
            Tuple of (list of Entity objects, dict mapping entity name to entity ID).
        """
        if not entities_data:
            return [], {}

        now = datetime.now(UTC)

        # Build embedding inputs for batch generation
        embedding_inputs = [EmbeddingService.build_embedding_input(e.name, e.description) for e in entities_data]

        # Generate embeddings in batch
        embeddings = await self._embedding_service.generate_embeddings_batch(embedding_inputs)

        entities: list[Entity] = []
        name_to_id: dict[str, str] = {}

        for i, entity_data in enumerate(entities_data):
            entity = Entity(
                org_id=org_id,
                entity_type=EntityType(entity_data.entity_type.value),
                name=entity_data.name,
                description=entity_data.description,
                properties=entity_data.properties,
                embedding=embeddings[i] if i < len(embeddings) else None,
                confidence_score=entity_data.confidence,
                first_seen_at=now,
                last_seen_at=now,
            )
            session.add(entity)
            entities.append(entity)
            name_to_id[entity_data.name] = entity.id

        # Flush to ensure entity IDs are available for FK references
        await session.flush()

        # Create entity_source junction records
        for entity in entities:
            entity_source = EntitySource(
                org_id=org_id,
                entity_id=entity.id,
                ingestion_source_id=ingestion_source_id,
            )
            session.add(entity_source)

        logger.info(
            "entities_stored",
            org_id=org_id,
            count=len(entities),
            ingestion_source_id=ingestion_source_id,
        )

        return entities, name_to_id

    async def store_extracted_relationships(
        self,
        session: AsyncSession,
        org_id: str,
        relationships_data: list[ExtractedRelationship],
        entity_name_to_id: dict[str, str],
    ) -> list[Relationship]:
        """Store extracted relationships, mapping entity names to IDs.

        Skips relationships where source or target entity is not found in the name-to-ID map.
        """
        if not relationships_data:
            return []

        relationships: list[Relationship] = []
        skipped = 0

        for rel_data in relationships_data:
            source_id = entity_name_to_id.get(rel_data.source_entity)
            target_id = entity_name_to_id.get(rel_data.target_entity)

            if not source_id or not target_id:
                skipped += 1
                logger.debug(
                    "relationship_skipped_missing_entity",
                    org_id=org_id,
                    source=rel_data.source_entity,
                    target=rel_data.target_entity,
                    source_found=source_id is not None,
                    target_found=target_id is not None,
                )
                continue

            relationship = Relationship(
                org_id=org_id,
                source_entity_id=source_id,
                target_entity_id=target_id,
                relationship_type=rel_data.relationship_type,
                properties=rel_data.properties,
                confidence_score=rel_data.confidence,
            )
            session.add(relationship)
            relationships.append(relationship)

        if skipped > 0:
            logger.warning(
                "relationships_skipped",
                org_id=org_id,
                skipped=skipped,
                total=len(relationships_data),
            )

        logger.info(
            "relationships_stored",
            org_id=org_id,
            count=len(relationships),
            skipped=skipped,
        )

        return relationships

    async def get_entity_details(
        self,
        session: AsyncSession,
        org_id: str,
        entity_id: str,
    ) -> EntityDetailResponse:
        """Get entity details with connected entities and related narratives."""
        from sqlalchemy import func, select

        from src.narrative.models import NarrativeResponse, Query

        # Fetch entity
        stmt = select(Entity).where(Entity.id == entity_id, Entity.org_id == org_id)
        result = await session.execute(stmt)
        entity = result.scalar_one_or_none()
        if entity is None:
            from src.graph.exceptions import EntityNotFoundError
            raise EntityNotFoundError(f"Entity {entity_id} not found")

        # Fetch connected entities (1 hop, both directions)
        outbound_stmt = (
            select(
                Entity.id,
                Entity.name,
                Entity.entity_type,
                Relationship.relationship_type,
            )
            .join(Relationship, Relationship.target_entity_id == Entity.id)
            .where(
                Relationship.source_entity_id == entity_id,
                Relationship.org_id == org_id,
            )
            .limit(10)
        )
        outbound_result = await session.execute(outbound_stmt)
        outbound_rows = outbound_result.all()

        inbound_stmt = (
            select(
                Entity.id,
                Entity.name,
                Entity.entity_type,
                Relationship.relationship_type,
            )
            .join(Relationship, Relationship.source_entity_id == Entity.id)
            .where(
                Relationship.target_entity_id == entity_id,
                Relationship.org_id == org_id,
            )
            .limit(10)
        )
        inbound_result = await session.execute(inbound_stmt)
        inbound_rows = inbound_result.all()

        # Deduplicate connected entities
        seen_ids: set[str] = set()
        connected: list[ConnectedEntity] = []
        for row in [*outbound_rows, *inbound_rows]:
            if row[0] not in seen_ids and len(connected) < 10:
                seen_ids.add(row[0])
                connected.append(
                    ConnectedEntity(
                        entity_id=row[0],
                        name=row[1],
                        entity_type=row[2].value if hasattr(row[2], "value") else str(row[2]),
                        relationship_type=row[3],
                    )
                )

        # Fetch related narratives (up to 5 recent)
        # Search narrative_responses.entities_referenced JSONB for this entity_id
        narratives_stmt = (
            select(Query.id, Query.query_text, NarrativeResponse.created_at)
            .join(NarrativeResponse, NarrativeResponse.query_id == Query.id)
            .where(
                NarrativeResponse.org_id == org_id,
                func.jsonb_path_exists(
                    NarrativeResponse.entities_referenced,
                    f'$[*] ? (@.entity_id == "{entity_id}")',
                ),
            )
            .order_by(NarrativeResponse.created_at.desc())
            .limit(5)
        )
        try:
            narratives_result = await session.execute(narratives_stmt)
            narrative_rows = narratives_result.all()
        except Exception:
            # Fallback if jsonb_path_exists is not available
            narrative_rows = []

        related: list[RelatedNarrative] = [
            RelatedNarrative(
                query_id=row[0],
                query_text=row[1],
                created_at=row[2],
            )
            for row in narrative_rows
        ]

        return EntityDetailResponse(
            entity_id=entity.id,
            name=entity.name,
            entity_type=entity.entity_type.value,
            description=entity.description,
            connected_entities=connected,
            related_narratives=related,
        )
