"""Narrative service: orchestrates query processing, retrieval, and generation."""

from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncGenerator

import structlog
from fastapi import Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.redis import get_redis_client
from src.graph.embeddings import EmbeddingService
from src.graph.traversal import GraphTraversalService
from src.ingestion.sanitizer import sanitize_for_extraction
from src.narrative.classifier import get_mode_params, resolve_response_mode
from src.narrative.exceptions import (
    NarrativeGenerationError,
    NarrativeNotFoundError,
    RateLimitExceededError,
    RetrievalError,
)
from src.narrative.models import NarrativeResponse, Query
from src.narrative.prompts import build_narrative_context, build_narrative_messages, build_system_prompt
from src.narrative.reconstruction import (
    assemble_entity_context,
    assemble_source_context,
)
from src.narrative.schemas import EntityReferenceDetail, NarrativeMetadataResponse, SourceMetadata
from src.narrative.streaming import stream_cached_response, stream_narrative_response

logger = structlog.get_logger()

# Cache configuration
NARRATIVE_CACHE_TTL = 3600  # 1 hour
RATE_LIMIT_WINDOW = 60  # 1 minute
RATE_LIMIT_MAX_REQUESTS = 10  # per org per minute


class NarrativeService:
    """Orchestrates the full Q&A pipeline: sanitize -> embed -> retrieve -> generate -> persist."""

    def __init__(
        self,
        traversal_service: GraphTraversalService | None = None,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self._traversal = traversal_service or GraphTraversalService()
        self._embedding = embedding_service or EmbeddingService()

    async def get_narrative_metadata(
        self,
        session: AsyncSession,
        org_id: str,
        narrative_response_id: str,
    ) -> NarrativeMetadataResponse:
        """Get enriched source metadata and entity references for a narrative response."""
        from datetime import UTC, datetime

        from sqlalchemy import select

        from src.graph.models import Entity
        from src.ingestion.models import IngestionSource

        # Load narrative response
        stmt = select(NarrativeResponse).where(
            NarrativeResponse.id == narrative_response_id,
            NarrativeResponse.org_id == org_id,
        )
        result = await session.execute(stmt)
        narrative = result.scalar_one_or_none()
        if narrative is None:
            raise NarrativeNotFoundError(f"Narrative response {narrative_response_id} not found")

        # Enrich sources
        enriched_sources: list[SourceMetadata] = []
        raw_sources: list[dict] = narrative.sources or []  # type: ignore[assignment]

        if raw_sources:
            source_ids = [s["ingestion_source_id"] for s in raw_sources if "ingestion_source_id" in s]
            if source_ids:
                src_stmt = select(IngestionSource).where(
                    IngestionSource.id.in_(source_ids),
                    IngestionSource.org_id == org_id,
                )
                src_result = await session.execute(src_stmt)
                sources_by_id = {s.id: s for s in src_result.scalars().all()}

                for ref in raw_sources:
                    src_id = ref.get("ingestion_source_id", "")
                    source = sources_by_id.get(src_id)
                    metadata = (source.metadata_ or {}) if source else {}

                    # Derive title from metadata based on source type
                    title = (
                        metadata.get("subject")
                        or metadata.get("channel_name")
                        or metadata.get("filename")
                        or metadata.get("page_title")
                        or (f"{source.source_type.value} source" if source else "Unknown source")
                    )

                    # Extract people
                    people = metadata.get("participants") or []
                    if not people:
                        author = metadata.get("author")
                        people = [author] if author else []

                    # Extract date
                    source_date_str = metadata.get("timestamp")
                    if source_date_str:
                        try:
                            source_date = datetime.fromisoformat(str(source_date_str))
                        except (ValueError, TypeError):
                            source_date = source.created_at if source else datetime.now(UTC)
                    else:
                        source_date = source.created_at if source else datetime.now(UTC)

                    enriched_sources.append(
                        SourceMetadata(
                            citation_number=ref.get("citation_number", 0),
                            source_type=source.source_type.value if source else "unknown",
                            title=title,
                            people=people,
                            date=source_date,
                            snippet=ref.get("snippet", ""),
                            ingestion_source_id=src_id,
                        )
                    )

        # Enrich entities
        enriched_entities: list[EntityReferenceDetail] = []
        raw_entities: list[dict] = narrative.entities_referenced or []  # type: ignore[assignment]

        if raw_entities:
            entity_ids = [e["entity_id"] for e in raw_entities if "entity_id" in e]
            if entity_ids:
                ent_stmt = select(Entity).where(
                    Entity.id.in_(entity_ids),
                    Entity.org_id == org_id,
                )
                ent_result = await session.execute(ent_stmt)
                entities_by_id = {e.id: e for e in ent_result.scalars().all()}

                for ref in raw_entities:
                    ent_id = ref.get("entity_id", "")
                    entity = entities_by_id.get(ent_id)
                    enriched_entities.append(
                        EntityReferenceDetail(
                            entity_id=ent_id,
                            name=ref.get("name", entity.name if entity else "Unknown"),
                            entity_type=ref.get("entity_type", entity.entity_type.value if entity else "person"),
                            description=entity.description if entity else None,
                        )
                    )

        return NarrativeMetadataResponse(
            sources=enriched_sources,
            entities=enriched_entities,
        )

    async def process_query(
        self,
        session: AsyncSession,
        org_id: str,
        user_id: str,
        query_text: str,
        request: Request,
        response_mode: str | None = None,
        thread_id: str | None = None,
    ) -> tuple[AsyncGenerator[str], str]:
        """Process a Q&A query and return an SSE stream generator and query ID.

        Pipeline:
        1. Sanitize query text
        2. Resolve response mode (explicit or auto-classify)
        3. Store query record (with thread_id and response_mode)
        4. Check rate limit
        5. Load thread history (if follow-up)
        6. Generate query embedding
        7. Hybrid retrieval (vector + keyword + adaptive graph traversal)
        8. Assemble context
        9. Check cache
        10. Stream narrative (or cached response)

        Returns:
            Tuple of (SSE generator, query_id)
        """
        # 1. Sanitize query text (Layer 1)
        sanitized_query = sanitize_for_extraction(query_text)
        if not sanitized_query:
            raise NarrativeGenerationError("Query text is empty after sanitization")

        # 2. Resolve response mode
        mode = resolve_response_mode(response_mode, sanitized_query)
        mode_params = get_mode_params(mode)

        logger.info(
            "response_mode_resolved",
            explicit_mode=response_mode,
            resolved_mode=mode,
            thread_id=thread_id,
        )

        # 3. Store query record
        query = Query(
            org_id=org_id,
            user_id=user_id,
            query_text=sanitized_query,
            thread_id=thread_id,
            response_mode=mode,
        )
        session.add(query)
        await session.flush()

        logger.info("query_stored", query_id=query.id, org_id=org_id)

        # 4. Check rate limit
        await self._check_rate_limit(org_id)

        # 5. Load thread history for conversational context
        conversation_history: list[dict[str, str]] | None = None
        if thread_id:
            conversation_history = await self._load_thread_history(
                session, org_id, thread_id
            )

        # 6. Generate query embedding
        try:
            embedding = await self._embedding.generate_embedding(sanitized_query)
            query.embedding = embedding
            await session.flush()
        except Exception as e:
            logger.error("embedding_generation_failed", error=str(e), query_id=query.id)
            raise RetrievalError(f"Failed to generate query embedding: {e}") from e

        # 7. Hybrid retrieval with adaptive depth
        top_k = mode_params["top_k"]
        max_hops = mode_params["max_hops"]

        try:
            initial_entities = await self._traversal.find_similar_entities(
                session=session,
                org_id=org_id,
                query_embedding=embedding,
                limit=top_k,
            )

            keyword_entities = await self._traversal.find_entities_by_name(
                session=session,
                org_id=org_id,
                query_text=sanitized_query,
                limit=min(top_k, 10),
            )
        except Exception as e:
            logger.error("retrieval_failed", error=str(e), query_id=query.id)
            raise RetrievalError(f"Entity retrieval failed: {e}") from e

        # Merge and deduplicate
        all_entity_ids: set[str] = set()
        all_entities: list[dict[str, object]] = []
        for entity in [*initial_entities, *keyword_entities]:
            if entity["id"] not in all_entity_ids:
                all_entity_ids.add(str(entity["id"]))
                all_entities.append(entity)

        logger.info(
            "query_classified",
            query_id=query.id,
            response_mode=mode,
            initial_entities=len(all_entities),
            top_k=top_k,
            max_hops=max_hops,
        )

        # Graph traversal for expanded context (adaptive depth)
        try:
            seed_ids = [str(e["id"]) for e in all_entities[:top_k]]

            # For "Go deeper" on existing thread: also include entities from previous responses
            if thread_id and mode == "deep":
                prev_entity_ids = await self._get_thread_entity_ids(
                    session, org_id, thread_id
                )
                for eid in prev_entity_ids:
                    if eid not in all_entity_ids:
                        seed_ids.append(eid)
                        all_entity_ids.add(eid)

            traversal_results = await self._traversal.traverse_neighbors(
                session=session,
                org_id=org_id,
                entity_ids=seed_ids,
                max_hops=max_hops,
            )

            # Add traversal entities
            for entity in traversal_results["entities"]:
                if entity["id"] not in all_entity_ids:
                    all_entity_ids.add(str(entity["id"]))
                    all_entities.append(entity)

            relationships = traversal_results["relationships"]

            # Fetch source context
            source_entity_ids = [str(e["id"]) for e in all_entities]
            sources = await self._traversal.fetch_source_context(
                session=session,
                org_id=org_id,
                entity_ids=source_entity_ids,
            )
        except Exception as e:
            logger.error("graph_traversal_failed", error=str(e), query_id=query.id)
            raise RetrievalError(f"Graph traversal failed: {e}") from e

        # 8. Assemble context
        entity_context = assemble_entity_context(all_entities, relationships)
        source_context = assemble_source_context(sources)
        context_str = build_narrative_context(entity_context, source_context)
        messages = build_narrative_messages(
            sanitized_query, context_str, conversation_history=conversation_history
        )

        # Build depth-aware system prompt
        system_prompt = build_system_prompt(mode)

        # 9. Check cache (skip for threaded follow-ups — context differs)
        cache_key: str | None = None
        if not thread_id:
            cache_key = self._build_cache_key(org_id, sanitized_query, all_entity_ids)
            cached = await self._get_cached_response(cache_key)

            if cached:
                logger.info("narrative_cache_hit", query_id=query.id)
                generator = self._stream_with_persistence(
                    stream_cached_response(cached, query.id),
                    session=session,
                    org_id=org_id,
                    query_id=query.id,
                    source_context=source_context,
                    entity_context=entity_context,
                    cache_key=None,
                )
                return generator, query.id

        # 10. Stream narrative
        logger.info(
            "narrative_generating",
            query_id=query.id,
            entity_count=len(all_entities),
            source_count=len(source_context),
            response_mode=mode,
        )

        raw_stream = stream_narrative_response(
            request=request,
            system_prompt=system_prompt,
            messages=messages,
            response_id=query.id,
            max_tokens=mode_params["max_tokens"],
            response_mode=mode,
            thread_id=thread_id or query.id,
        )

        generator = self._stream_with_persistence(
            raw_stream,
            session=session,
            org_id=org_id,
            query_id=query.id,
            source_context=source_context,
            entity_context=entity_context,
            cache_key=cache_key,
        )

        return generator, query.id

    async def get_query_history(
        self,
        session: AsyncSession,
        org_id: str,
        cursor: str | None = None,
        limit: int = 20,
        search: str | None = None,
    ) -> dict:
        """Get paginated query history for an organization (root queries only)."""
        from datetime import datetime as dt

        from sqlalchemy import or_, select

        stmt = (
            select(Query, NarrativeResponse)
            .join(NarrativeResponse, NarrativeResponse.query_id == Query.id)
            .where(Query.org_id == org_id)
            .where(Query.thread_id.is_(None))  # Only root queries (thread starters)
            .order_by(Query.created_at.desc())
        )

        if cursor:
            cursor_dt = dt.fromisoformat(cursor)
            stmt = stmt.where(Query.created_at < cursor_dt)

        if search:
            search_pattern = f"%{search}%"
            stmt = stmt.where(
                or_(
                    Query.query_text.ilike(search_pattern),
                    NarrativeResponse.narrative_text.ilike(search_pattern),
                )
            )

        stmt = stmt.limit(limit + 1)  # Fetch one extra to determine has_more
        result = await session.execute(stmt)
        rows = result.fetchall()

        has_more = len(rows) > limit
        items = rows[:limit]

        return {
            "items": [
                {
                    "id": q.id,
                    "query_text": q.query_text,
                    "created_at": q.created_at.isoformat(),
                    "source_count": len(nr.sources) if nr.sources else 0,
                    "narrative_preview": (nr.narrative_text[:200] if nr.narrative_text else ""),
                    "thread_id": q.id,  # Root query ID serves as thread ID
                    "response_mode": q.response_mode,
                }
                for q, nr in items
            ],
            "next_cursor": (items[-1][0].created_at.isoformat() if has_more and items else None),
            "has_more": has_more,
        }

    async def create_share_link(
        self,
        session: AsyncSession,
        org_id: str,
        narrative_id: str,
    ) -> dict:
        """Create or retrieve a shareable link for a narrative response."""
        from cuid2 import cuid_wrapper
        from sqlalchemy import select

        generate_cuid = cuid_wrapper()

        stmt = (
            select(NarrativeResponse)
            .join(Query, Query.id == NarrativeResponse.query_id)
            .where(NarrativeResponse.id == narrative_id)
            .where(Query.org_id == org_id)
        )
        result = await session.execute(stmt)
        nr = result.scalar_one_or_none()
        if nr is None:
            raise NarrativeNotFoundError(f"Narrative response {narrative_id} not found")

        if not nr.share_token:
            nr.share_token = generate_cuid()
            await session.flush()

        return {"share_url": f"/shared/{nr.share_token}"}

    async def get_shared_narrative(
        self,
        session: AsyncSession,
        org_id: str,
        share_token: str,
    ) -> dict:
        """Retrieve a shared narrative by token, scoped to the requesting user's org."""
        from sqlalchemy import select

        stmt = (
            select(NarrativeResponse, Query)
            .join(Query, Query.id == NarrativeResponse.query_id)
            .where(NarrativeResponse.share_token == share_token)
            .where(Query.org_id == org_id)
        )
        result = await session.execute(stmt)
        row = result.first()
        if row is None:
            raise NarrativeNotFoundError("Shared narrative not found")

        nr, q = row
        return {
            "query_id": q.id,
            "narrative_response_id": nr.id,
            "narrative_text": nr.narrative_text,
            "sources": nr.sources or [],
            "entities_referenced": nr.entities_referenced or [],
            "created_at": nr.created_at.isoformat(),
        }

    async def get_thread_detail(
        self,
        session: AsyncSession,
        org_id: str,
        thread_id: str,
    ) -> dict:
        """Get all Q&A pairs in a thread, ordered chronologically."""
        from sqlalchemy import or_, select

        # Verify thread exists and belongs to org
        stmt = (
            select(Query)
            .where(Query.id == thread_id)
            .where(Query.org_id == org_id)
            .where(Query.thread_id.is_(None))  # Must be a root query
        )
        result = await session.execute(stmt)
        root_query = result.scalar_one_or_none()
        if root_query is None:
            raise NarrativeNotFoundError(f"Thread {thread_id} not found")

        # Load all queries in thread with their narrative responses
        stmt = (
            select(Query, NarrativeResponse)
            .join(NarrativeResponse, NarrativeResponse.query_id == Query.id)
            .where(Query.org_id == org_id)
            .where(or_(Query.id == thread_id, Query.thread_id == thread_id))
            .order_by(Query.created_at.asc())
        )
        result = await session.execute(stmt)
        rows = result.fetchall()

        queries = []
        for q, nr in rows:
            queries.append({
                "id": q.id,
                "query_text": q.query_text,
                "created_at": q.created_at.isoformat(),
                "response_mode": q.response_mode,
                "narrative": {
                    "query_id": q.id,
                    "narrative_response_id": nr.id,
                    "narrative_text": nr.narrative_text,
                    "sources": nr.sources or [],
                    "entities_referenced": nr.entities_referenced or [],
                    "created_at": nr.created_at.isoformat(),
                },
            })

        return {"thread_id": thread_id, "queries": queries}

    async def _load_thread_history(
        self,
        session: AsyncSession,
        org_id: str,
        thread_id: str,
        limit: int = 5,
    ) -> list[dict[str, str]]:
        """Load previous Q&A pairs from a thread for conversation context."""
        from sqlalchemy import or_, select

        stmt = (
            select(Query.query_text, NarrativeResponse.narrative_text)
            .join(NarrativeResponse, NarrativeResponse.query_id == Query.id)
            .where(Query.org_id == org_id)
            .where(or_(Query.id == thread_id, Query.thread_id == thread_id))
            .order_by(Query.created_at.asc())
            .limit(limit)
        )

        result = await session.execute(stmt)
        history: list[dict[str, str]] = []
        for row in result.fetchall():
            history.append({"role": "user", "content": row[0]})
            history.append({"role": "assistant", "content": row[1]})

        logger.info(
            "thread_history_loaded",
            thread_id=thread_id,
            exchange_count=len(history) // 2,
        )
        return history

    async def _get_thread_entity_ids(
        self,
        session: AsyncSession,
        org_id: str,
        thread_id: str,
    ) -> list[str]:
        """Get entity IDs from previous responses in the thread for expanded context."""
        from sqlalchemy import or_, select

        stmt = (
            select(NarrativeResponse.entities_referenced)
            .join(Query, Query.id == NarrativeResponse.query_id)
            .where(Query.org_id == org_id)
            .where(or_(Query.id == thread_id, Query.thread_id == thread_id))
        )
        result = await session.execute(stmt)
        entity_ids: list[str] = []
        for (entities_json,) in result.fetchall():
            if entities_json:
                for entity_ref in entities_json:
                    eid = entity_ref.get("entity_id")
                    if eid:
                        entity_ids.append(eid)
        return entity_ids

    async def _stream_with_persistence(
        self,
        stream: AsyncGenerator[str],
        session: AsyncSession,
        org_id: str,
        query_id: str,
        source_context: list[dict[str, object]],
        entity_context: list[dict[str, object]],
        cache_key: str | None,
    ) -> AsyncGenerator[str]:
        """Wrap a stream to collect text and persist after completion."""
        accumulated_text = ""

        async for chunk in stream:
            # Extract text from text-delta events for accumulation
            if chunk.startswith("data: ") and '"text-delta"' in chunk:
                try:
                    data = json.loads(chunk[6:].strip())
                    if data.get("type") == "text-delta":
                        accumulated_text += data.get("delta", "")
                except (json.JSONDecodeError, KeyError):
                    pass
            yield chunk

        # Persist response after stream completes
        if accumulated_text:
            try:
                sources_json = [
                    {
                        "ingestion_source_id": str(s["ingestion_source_id"]),
                        "citation_number": s["citation_number"],
                        "snippet": str(s.get("snippet", "")),
                    }
                    for s in source_context
                ]
                entities_json = [
                    {
                        "entity_id": str(e["id"]),
                        "name": str(e["name"]),
                        "entity_type": str(e["entity_type"]),
                    }
                    for e in entity_context
                ]

                response = NarrativeResponse(
                    org_id=org_id,
                    query_id=query_id,
                    narrative_text=accumulated_text,
                    sources=sources_json,
                    entities_referenced=entities_json,
                )
                session.add(response)
                await session.commit()

                logger.info(
                    "narrative_persisted",
                    query_id=query_id,
                    response_id=response.id,
                    text_length=len(accumulated_text),
                )

                # Cache the response
                if cache_key:
                    await self._set_cached_response(cache_key, accumulated_text)
            except Exception as e:
                logger.error("narrative_persistence_failed", error=str(e), query_id=query_id)

    @staticmethod
    def _build_cache_key(org_id: str, query_text: str, entity_ids: set[str]) -> str:
        """Build Redis cache key from query + context."""
        sorted_ids = ",".join(sorted(entity_ids))
        content = f"{query_text}:{sorted_ids}"
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
        return f"org:{org_id}:narrative:cache:{content_hash}"

    @staticmethod
    async def _get_cached_response(cache_key: str) -> str | None:
        """Check Redis cache for a previous response."""
        redis: Redis | None = await get_redis_client()
        if redis is None:
            return None
        try:
            cached = await redis.get(cache_key)
            return cached.decode() if cached else None
        except Exception:
            return None

    @staticmethod
    async def _set_cached_response(cache_key: str, text: str) -> None:
        """Store narrative response in Redis cache."""
        redis: Redis | None = await get_redis_client()
        if redis is None:
            return
        try:
            await redis.set(cache_key, text.encode(), ex=NARRATIVE_CACHE_TTL)
        except Exception as e:
            logger.warning("cache_set_failed", error=str(e), cache_key=cache_key)

    @staticmethod
    async def _check_rate_limit(org_id: str) -> None:
        """Check and enforce per-org Q&A rate limit using Redis sliding window."""
        redis: Redis | None = await get_redis_client()
        if redis is None:
            return  # No rate limiting without Redis

        rate_key = f"ratelimit:{org_id}:qa"
        try:
            current = await redis.incr(rate_key)
            if current == 1:
                await redis.expire(rate_key, RATE_LIMIT_WINDOW)
            if current > RATE_LIMIT_MAX_REQUESTS:
                raise RateLimitExceededError()
        except RateLimitExceededError:
            raise
        except Exception as e:
            logger.warning("rate_limit_check_failed", error=str(e), org_id=org_id)
