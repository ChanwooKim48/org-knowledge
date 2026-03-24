"""Graph traversal service: vector search, recursive CTE traversal, hybrid retrieval."""

from __future__ import annotations

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.graph.models import Entity, EntitySource, Relationship
from src.ingestion.models import IngestionSource

logger = structlog.get_logger()


class GraphTraversalService:
    """Traverse the entity graph for Q&A retrieval."""

    async def find_similar_entities(
        self,
        session: AsyncSession,
        org_id: str,
        query_embedding: list[float],
        limit: int = 20,
    ) -> list[dict[str, object]]:
        """Find entities by vector cosine similarity using pgvector.

        Returns entities ordered by similarity (nearest first).
        """
        distance = Entity.embedding.cosine_distance(query_embedding)

        stmt = (
            select(Entity)
            .where(Entity.org_id == org_id)
            .where(Entity.embedding.is_not(None))
            .where(Entity.merged_into_id.is_(None))
            .order_by(distance)
            .limit(limit)
        )

        result = await session.execute(stmt)
        entities = result.scalars().all()

        return [
            {
                "id": e.id,
                "name": e.name,
                "entity_type": e.entity_type.value if hasattr(e.entity_type, "value") else str(e.entity_type),
                "description": e.description,
                "properties": e.properties,
            }
            for e in entities
        ]

    async def find_entities_by_name(
        self,
        session: AsyncSession,
        org_id: str,
        query_text: str,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        """Find entities by keyword matching on name.

        Splits query into words and matches entities whose name contains any word.
        """
        words = [w.strip() for w in query_text.split() if len(w.strip()) > 2]
        if not words:
            return []

        # Build OR conditions for each word
        conditions = [Entity.name.ilike(f"%{word}%") for word in words]

        from sqlalchemy import or_

        stmt = (
            select(Entity)
            .where(Entity.org_id == org_id)
            .where(Entity.merged_into_id.is_(None))
            .where(or_(*conditions))
            .limit(limit)
        )

        result = await session.execute(stmt)
        entities = result.scalars().all()

        return [
            {
                "id": e.id,
                "name": e.name,
                "entity_type": e.entity_type.value if hasattr(e.entity_type, "value") else str(e.entity_type),
                "description": e.description,
                "properties": e.properties,
            }
            for e in entities
        ]

    async def traverse_neighbors(
        self,
        session: AsyncSession,
        org_id: str,
        entity_ids: list[str],
        max_hops: int = 2,
    ) -> dict[str, list[dict[str, object]]]:
        """Traverse graph neighbors using recursive CTE for 1-N hops.

        Returns dict with 'entities' and 'relationships' lists.
        """
        if not entity_ids:
            return {"entities": [], "relationships": []}

        # Collect all relationships within hop distance
        all_relationship_data: list[dict[str, object]] = []
        all_entity_ids: set[str] = set(entity_ids)
        frontier: set[str] = set(entity_ids)

        for hop in range(max_hops):
            if not frontier:
                break

            # Outbound relationships
            outbound_stmt = (
                select(Relationship)
                .where(Relationship.org_id == org_id)
                .where(Relationship.source_entity_id.in_(frontier))
            )
            outbound_result = await session.execute(outbound_stmt)
            outbound_rels = outbound_result.scalars().all()

            # Inbound relationships
            inbound_stmt = (
                select(Relationship)
                .where(Relationship.org_id == org_id)
                .where(Relationship.target_entity_id.in_(frontier))
            )
            inbound_result = await session.execute(inbound_stmt)
            inbound_rels = inbound_result.scalars().all()

            next_frontier: set[str] = set()
            for rel in outbound_rels:
                all_relationship_data.append({
                    "id": rel.id,
                    "source_entity_id": rel.source_entity_id,
                    "target_entity_id": rel.target_entity_id,
                    "relationship_type": rel.relationship_type,
                })
                if rel.target_entity_id not in all_entity_ids:
                    next_frontier.add(rel.target_entity_id)
                    all_entity_ids.add(rel.target_entity_id)

            for rel in inbound_rels:
                all_relationship_data.append({
                    "id": rel.id,
                    "source_entity_id": rel.source_entity_id,
                    "target_entity_id": rel.target_entity_id,
                    "relationship_type": rel.relationship_type,
                })
                if rel.source_entity_id not in all_entity_ids:
                    next_frontier.add(rel.source_entity_id)
                    all_entity_ids.add(rel.source_entity_id)

            frontier = next_frontier

        # Fetch all discovered entity details (excluding seed entities — caller already has them)
        new_entity_ids = all_entity_ids - set(entity_ids)
        new_entities: list[dict[str, object]] = []

        if new_entity_ids:
            entity_stmt = (
                select(Entity)
                .where(Entity.org_id == org_id)
                .where(Entity.id.in_(new_entity_ids))
                .where(Entity.merged_into_id.is_(None))
            )
            entity_result = await session.execute(entity_stmt)
            for e in entity_result.scalars().all():
                new_entities.append({
                    "id": e.id,
                    "name": e.name,
                    "entity_type": e.entity_type.value if hasattr(e.entity_type, "value") else str(e.entity_type),
                    "description": e.description,
                    "properties": e.properties,
                })

        logger.info(
            "graph_traversal_complete",
            org_id=org_id,
            seed_count=len(entity_ids),
            max_hops=max_hops,
            new_entities=len(new_entities),
            relationships=len(all_relationship_data),
        )

        return {
            "entities": new_entities,
            "relationships": all_relationship_data,
        }

    async def traverse_neighbors_adaptive(
        self,
        session: AsyncSession,
        org_id: str,
        entity_ids: list[str],
        max_hops: int = 2,
        max_entities: int = 25,
    ) -> list[str]:
        """Variable-depth graph traversal using a single recursive CTE.

        More efficient than traverse_neighbors for adaptive depth since it
        executes as a single database round-trip regardless of hop count.

        Returns list of all entity IDs within max_hops distance (including seeds).
        """
        if not entity_ids:
            return []

        result = await session.execute(
            text("""
                WITH RECURSIVE graph_walk AS (
                    SELECT id AS entity_id, 0 AS depth
                    FROM entities
                    WHERE id = ANY(:seed_ids) AND org_id = :org_id
                    UNION
                    SELECT
                        CASE WHEN r.source_entity_id = gw.entity_id
                             THEN r.target_entity_id
                             ELSE r.source_entity_id END,
                        gw.depth + 1
                    FROM graph_walk gw
                    JOIN relationships r ON (
                        r.source_entity_id = gw.entity_id
                        OR r.target_entity_id = gw.entity_id
                    )
                    WHERE gw.depth < :max_depth AND r.org_id = :org_id
                )
                SELECT DISTINCT entity_id FROM graph_walk LIMIT :max_entities
            """),
            {
                "seed_ids": entity_ids,
                "org_id": org_id,
                "max_depth": max_hops,
                "max_entities": max_entities,
            },
        )

        entity_id_list = [row[0] for row in result.fetchall()]

        logger.info(
            "adaptive_traversal_complete",
            org_id=org_id,
            seed_count=len(entity_ids),
            max_hops=max_hops,
            max_entities=max_entities,
            result_count=len(entity_id_list),
        )

        return entity_id_list

    async def fetch_source_context(
        self,
        session: AsyncSession,
        org_id: str,
        entity_ids: list[str],
    ) -> list[dict[str, object]]:
        """Fetch ingestion sources linked to entities via entity_sources junction table."""
        if not entity_ids:
            return []

        stmt = (
            select(IngestionSource)
            .join(EntitySource, EntitySource.ingestion_source_id == IngestionSource.id)
            .where(EntitySource.entity_id.in_(entity_ids))
            .where(IngestionSource.org_id == org_id)
            .distinct()
        )

        result = await session.execute(stmt)
        sources = result.scalars().all()

        return [
            {
                "id": s.id,
                "source_type": s.source_type.value if hasattr(s.source_type, "value") else str(s.source_type),
                "source_ref": s.source_ref,
                "raw_content": s.raw_content,
                "metadata_": s.metadata_,
            }
            for s in sources
        ]
