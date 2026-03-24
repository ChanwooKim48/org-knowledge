"""Entity resolution and deduplication service."""

from __future__ import annotations

from datetime import UTC, datetime

import structlog
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from src.graph.embeddings import EmbeddingService
from src.graph.models import Entity, EntitySource, EntityType, PendingResolution, Relationship
from src.graph.schemas import MergeResult, ResolutionCandidate, ResolutionResult

logger = structlog.get_logger()

# Confidence thresholds
AUTO_MERGE_THRESHOLD = 0.9
REVIEW_THRESHOLD = 0.7

# Cosine distance threshold (similarity > 0.85 means distance < 0.15)
COSINE_DISTANCE_THRESHOLD = 0.15


class EntityResolutionService:
    """Find and merge duplicate entities in the knowledge graph."""

    def __init__(self, embedding_service: EmbeddingService | None = None) -> None:
        self._embedding_service = embedding_service or EmbeddingService()

    async def find_candidates(
        self,
        session: AsyncSession,
        org_id: str,
    ) -> list[ResolutionCandidate]:
        """Find candidate duplicate entity pairs within an org.

        Uses two strategies:
        1. Exact name matching (case-insensitive)
        2. Vector embedding cosine similarity

        Returns deduplicated, scored candidate pairs.
        """
        candidates: dict[tuple[str, str], ResolutionCandidate] = {}

        # Process each entity type separately to limit comparison space
        for entity_type in EntityType:
            await self._find_name_match_candidates(session, org_id, entity_type, candidates)
            await self._find_vector_similarity_candidates(session, org_id, entity_type, candidates)

        return list(candidates.values())

    async def _find_name_match_candidates(
        self,
        session: AsyncSession,
        org_id: str,
        entity_type: EntityType,
        candidates: dict[tuple[str, str], ResolutionCandidate],
    ) -> None:
        """Find entities with exact name matches (case-insensitive)."""
        # Find duplicate name groups
        dupe_names_stmt = (
            select(func.lower(Entity.name).label("lower_name"))
            .where(
                Entity.org_id == org_id,
                Entity.entity_type == entity_type,
                Entity.merged_into_id.is_(None),
            )
            .group_by(func.lower(Entity.name))
            .having(func.count() > 1)
        )
        result = await session.execute(dupe_names_stmt)
        dupe_names = [row.lower_name for row in result]

        for lower_name in dupe_names:
            # Get all entities with this name
            entities_stmt = (
                select(Entity)
                .where(
                    Entity.org_id == org_id,
                    Entity.entity_type == entity_type,
                    Entity.merged_into_id.is_(None),
                    func.lower(Entity.name) == lower_name,
                )
                .order_by(Entity.id)
            )
            result = await session.execute(entities_stmt)
            entities = list(result.scalars().all())

            # Create pairs from all entities with the same name
            for i in range(len(entities)):
                for j in range(i + 1, len(entities)):
                    a, b = entities[i], entities[j]
                    pair_key = _normalize_pair(a.id, b.id)

                    # Name match gives name_similarity=1.0, vector_similarity estimated at 0.5
                    # Combined: 0.5*1.0 + 0.5*0.5 = 0.75 minimum for exact name match
                    # But if embeddings are also similar, it goes higher
                    name_score = 1.0
                    vector_score = await self._compute_vector_similarity(a, b)
                    confidence = 0.5 * name_score + 0.5 * vector_score

                    reasons = ["exact_name_match"]
                    if vector_score > (1.0 - COSINE_DISTANCE_THRESHOLD):
                        reasons.append("vector_similarity")

                    if pair_key in candidates:
                        # Update if higher confidence
                        if confidence > candidates[pair_key].confidence_score:
                            candidates[pair_key] = ResolutionCandidate(
                                entity_a_id=pair_key[0],
                                entity_b_id=pair_key[1],
                                entity_a_name=a.name if a.id == pair_key[0] else b.name,
                                entity_b_name=b.name if b.id == pair_key[1] else a.name,
                                confidence_score=confidence,
                                match_reasons=reasons,
                            )
                    else:
                        candidates[pair_key] = ResolutionCandidate(
                            entity_a_id=pair_key[0],
                            entity_b_id=pair_key[1],
                            entity_a_name=a.name if a.id == pair_key[0] else b.name,
                            entity_b_name=b.name if b.id == pair_key[1] else a.name,
                            confidence_score=confidence,
                            match_reasons=reasons,
                        )

    async def _find_vector_similarity_candidates(
        self,
        session: AsyncSession,
        org_id: str,
        entity_type: EntityType,
        candidates: dict[tuple[str, str], ResolutionCandidate],
    ) -> None:
        """Find entities with similar embeddings using pgvector cosine distance."""
        # Get all active entities of this type that have embeddings
        entities_stmt = (
            select(Entity)
            .where(
                Entity.org_id == org_id,
                Entity.entity_type == entity_type,
                Entity.merged_into_id.is_(None),
                Entity.embedding.isnot(None),
            )
            .order_by(Entity.id)
        )
        result = await session.execute(entities_stmt)
        entities = list(result.scalars().all())

        # Compare each pair using cosine distance
        for i in range(len(entities)):
            for j in range(i + 1, len(entities)):
                a, b = entities[i], entities[j]
                pair_key = _normalize_pair(a.id, b.id)

                # Skip if already found with high confidence via name match
                if pair_key in candidates and candidates[pair_key].confidence_score > AUTO_MERGE_THRESHOLD:
                    continue

                vector_score = await self._compute_vector_similarity(a, b)

                if vector_score <= (1.0 - COSINE_DISTANCE_THRESHOLD):
                    continue

                # Name similarity: check case-insensitive
                name_score = 1.0 if a.name.lower() == b.name.lower() else 0.0
                confidence = 0.5 * name_score + 0.5 * vector_score

                # Only include if meets minimum review threshold
                if confidence < REVIEW_THRESHOLD:
                    # Even pure vector matches with high similarity are worth considering
                    # Use vector_score alone as confidence for pure vector matches
                    if vector_score > AUTO_MERGE_THRESHOLD:
                        confidence = vector_score
                    else:
                        continue

                reasons = []
                if name_score > 0:
                    reasons.append("exact_name_match")
                reasons.append("vector_similarity")

                if pair_key not in candidates or confidence > candidates[pair_key].confidence_score:
                    candidates[pair_key] = ResolutionCandidate(
                        entity_a_id=pair_key[0],
                        entity_b_id=pair_key[1],
                        entity_a_name=a.name if a.id == pair_key[0] else b.name,
                        entity_b_name=b.name if b.id == pair_key[1] else a.name,
                        confidence_score=confidence,
                        match_reasons=reasons,
                    )

    @staticmethod
    async def _compute_vector_similarity(entity_a: Entity, entity_b: Entity) -> float:
        """Compute cosine similarity between two entities' embeddings.

        Returns 0.0 if either entity lacks an embedding.
        """
        if entity_a.embedding is None or entity_b.embedding is None:
            return 0.0

        # Compute cosine similarity manually from loaded embeddings
        a = entity_a.embedding
        b = entity_b.embedding
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot_product / (norm_a * norm_b)

    async def choose_canonical(
        self,
        session: AsyncSession,
        entity_a: Entity,
        entity_b: Entity,
    ) -> tuple[Entity, Entity]:
        """Choose which entity is canonical (kept) and which is merged.

        Priority: more entity_sources > earlier first_seen_at > has description.
        Returns (canonical, to_merge).
        """
        # Load entity_sources counts
        a_sources_stmt = select(func.count()).select_from(EntitySource).where(EntitySource.entity_id == entity_a.id)
        b_sources_stmt = select(func.count()).select_from(EntitySource).where(EntitySource.entity_id == entity_b.id)
        a_count = (await session.execute(a_sources_stmt)).scalar() or 0
        b_count = (await session.execute(b_sources_stmt)).scalar() or 0

        if a_count != b_count:
            return (entity_a, entity_b) if a_count > b_count else (entity_b, entity_a)

        # Tie-break: earlier first_seen_at
        a_seen = entity_a.first_seen_at or datetime.max.replace(tzinfo=UTC)
        b_seen = entity_b.first_seen_at or datetime.max.replace(tzinfo=UTC)
        if a_seen != b_seen:
            return (entity_a, entity_b) if a_seen < b_seen else (entity_b, entity_a)

        # Tie-break: has description
        if entity_a.description and not entity_b.description:
            return (entity_a, entity_b)
        if entity_b.description and not entity_a.description:
            return (entity_b, entity_a)

        # Default: entity_a is canonical (arbitrary but deterministic)
        return (entity_a, entity_b)

    async def merge_entities(
        self,
        session: AsyncSession,
        org_id: str,
        canonical_id: str,
        merged_id: str,
    ) -> MergeResult:
        """Merge one entity into another.

        Re-points relationships, transfers entity_sources, enriches canonical,
        soft-deletes merged entity, and regenerates canonical embedding.
        """
        # Load both entities with their relationships
        canonical = await session.get(
            Entity,
            canonical_id,
            options=[selectinload(Entity.entity_sources)],
        )
        merged = await session.get(
            Entity,
            merged_id,
            options=[selectinload(Entity.entity_sources)],
        )

        if not canonical or not merged:
            raise ValueError(f"Entity not found: canonical={canonical_id}, merged={merged_id}")

        # 1. Re-point relationships from merged to canonical
        rels_source_result = await session.execute(
            update(Relationship)
            .where(
                Relationship.source_entity_id == merged_id,
                Relationship.org_id == org_id,
            )
            .values(source_entity_id=canonical_id)
            .returning(Relationship.id)
        )
        rels_target_result = await session.execute(
            update(Relationship)
            .where(
                Relationship.target_entity_id == merged_id,
                Relationship.org_id == org_id,
            )
            .values(target_entity_id=canonical_id)
            .returning(Relationship.id)
        )
        rels_transferred = len(rels_source_result.all()) + len(rels_target_result.all())

        # Remove duplicate relationships after re-pointing
        await self._deduplicate_relationships(session, canonical_id, org_id)

        # 2. Transfer entity_sources from merged to canonical
        existing_source_ids = {es.ingestion_source_id for es in canonical.entity_sources}
        sources_transferred = 0

        for es in merged.entity_sources:
            if es.ingestion_source_id not in existing_source_ids:
                es.entity_id = canonical_id
                sources_transferred += 1
            else:
                await session.delete(es)

        # 3. Enrich canonical description and properties
        if merged.description and canonical.description:
            canonical.description = f"{canonical.description}\n\n{merged.description}"
        elif merged.description:
            canonical.description = merged.description

        if merged.properties:
            canonical.properties = {**(canonical.properties or {}), **merged.properties}
            flag_modified(canonical, "properties")

        # 4. Update canonical last_seen_at
        if merged.last_seen_at:
            if canonical.last_seen_at is None or merged.last_seen_at > canonical.last_seen_at:
                canonical.last_seen_at = merged.last_seen_at

        # 5. Soft-delete merged entity
        merged.merged_into_id = canonical_id

        # 6. Regenerate canonical embedding
        embedding_input = EmbeddingService.build_embedding_input(canonical.name, canonical.description)
        canonical.embedding = await self._embedding_service.generate_embedding(embedding_input)

        await session.flush()

        logger.info(
            "entities_merged",
            org_id=org_id,
            canonical_id=canonical_id,
            merged_id=merged_id,
            relationships_transferred=rels_transferred,
            sources_transferred=sources_transferred,
        )

        return MergeResult(
            canonical_entity_id=canonical_id,
            merged_entity_id=merged_id,
            relationships_transferred=rels_transferred,
            sources_transferred=sources_transferred,
        )

    @staticmethod
    async def _deduplicate_relationships(
        session: AsyncSession,
        entity_id: str,
        org_id: str,
    ) -> None:
        """Remove duplicate relationships after re-pointing.

        Keeps the relationship with the higher confidence_score.
        """
        # Find duplicates: same (source_entity_id, target_entity_id, relationship_type)
        rels_stmt = (
            select(Relationship)
            .where(
                Relationship.org_id == org_id,
                (Relationship.source_entity_id == entity_id) | (Relationship.target_entity_id == entity_id),
            )
            .order_by(
                Relationship.source_entity_id,
                Relationship.target_entity_id,
                Relationship.relationship_type,
                Relationship.confidence_score.desc().nulls_last(),
            )
        )
        result = await session.execute(rels_stmt)
        rels = list(result.scalars().all())

        seen: set[tuple[str, str, str]] = set()
        to_delete: list[str] = []

        for rel in rels:
            key = (rel.source_entity_id, rel.target_entity_id, rel.relationship_type)
            if key in seen:
                to_delete.append(rel.id)
            else:
                seen.add(key)

        if to_delete:
            await session.execute(delete(Relationship).where(Relationship.id.in_(to_delete)))

    async def resolve_for_org(
        self,
        session: AsyncSession,
        org_id: str,
    ) -> ResolutionResult:
        """Run full entity resolution for an organization.

        Finds candidate duplicates, auto-merges high confidence pairs,
        flags medium confidence pairs for admin review, skips low confidence.
        """
        candidates = await self.find_candidates(session, org_id)

        result = ResolutionResult(
            org_id=org_id,
            candidates_found=len(candidates),
        )

        for candidate in candidates:
            if candidate.confidence_score > AUTO_MERGE_THRESHOLD:
                # High confidence: auto-merge
                entity_a = await session.get(Entity, candidate.entity_a_id)
                entity_b = await session.get(Entity, candidate.entity_b_id)

                if not entity_a or not entity_b:
                    continue
                # Skip if either was already merged in this run
                if entity_a.merged_into_id is not None or entity_b.merged_into_id is not None:
                    continue

                canonical, to_merge = await self.choose_canonical(session, entity_a, entity_b)
                merge_result = await self.merge_entities(session, org_id, canonical.id, to_merge.id)
                result.merge_results.append(merge_result)
                result.auto_merged += 1

            elif candidate.confidence_score >= REVIEW_THRESHOLD:
                # Medium confidence: flag for admin review
                a_id, b_id = _normalize_pair(candidate.entity_a_id, candidate.entity_b_id)

                # Check if pending resolution already exists
                existing_stmt = select(PendingResolution).where(
                    PendingResolution.org_id == org_id,
                    PendingResolution.entity_a_id == a_id,
                    PendingResolution.entity_b_id == b_id,
                )
                existing = (await session.execute(existing_stmt)).scalar_one_or_none()

                if not existing:
                    pending = PendingResolution(
                        org_id=org_id,
                        entity_a_id=a_id,
                        entity_b_id=b_id,
                        confidence_score=candidate.confidence_score,
                    )
                    session.add(pending)

                    logger.info(
                        "candidate_flagged",
                        org_id=org_id,
                        entity_a_id=a_id,
                        entity_b_id=b_id,
                        confidence=candidate.confidence_score,
                    )

                result.flagged_for_review += 1

            else:
                # Low confidence: skip
                result.skipped += 1

        logger.info(
            "resolution_completed",
            org_id=org_id,
            candidates_found=result.candidates_found,
            auto_merged=result.auto_merged,
            flagged_for_review=result.flagged_for_review,
            skipped=result.skipped,
        )

        return result


def _normalize_pair(id_a: str, id_b: str) -> tuple[str, str]:
    """Normalize a pair of entity IDs so the smaller ID is always first."""
    return (id_a, id_b) if id_a < id_b else (id_b, id_a)
