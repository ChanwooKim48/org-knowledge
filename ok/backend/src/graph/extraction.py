"""Entity extraction service using Anthropic Claude Haiku via tool use."""

from __future__ import annotations

from typing import Any

import structlog
from anthropic import AsyncAnthropic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.graph.models import EntityType
from src.graph.schemas import ExtractedEntity, ExtractedRelationship, ExtractionResult
from src.graph.service import GraphService
from src.ingestion.models import IngestionSource, ProcessingStatus
from src.ingestion.sanitizer import (
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_prompt,
    sanitize_for_extraction,
)

logger = structlog.get_logger()


async def _update_processing_status(org_id: str, source_id: str, status: ProcessingStatus) -> None:
    """Update processing_status in a separate transaction so polling sees it immediately."""
    from src.core.database import async_session

    if async_session is None:
        return
    async with async_session() as session:
        from sqlalchemy import text

        await session.execute(text(f"SET app.current_org_id = '{org_id}'"))
        await session.execute(
            text("UPDATE ingestion_sources SET processing_status = :status WHERE id = :id AND org_id = :org_id"),
            {"status": status.value, "id": source_id, "org_id": org_id},
        )
        await session.commit()


EXTRACTION_MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 16384

# Valid entity types for validation
VALID_ENTITY_TYPES = {e.value for e in EntityType}

# Anthropic tool schema for structured entity extraction
EXTRACTION_TOOL: dict[str, Any] = {
    "name": "store_extracted_entities",
    "description": "Store extracted organizational entities and relationships from text content",
    "input_schema": {
        "type": "object",
        "properties": {
            "entities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Entity name (person's full name, project name, decision title, event name)",
                        },
                        "entity_type": {
                            "type": "string",
                            "enum": ["person", "project", "decision", "event"],
                        },
                        "description": {
                            "type": "string",
                            "description": "Brief description of the entity in this context",
                        },
                        "properties": {
                            "type": "object",
                            "description": "Additional properties: role, date, context, department, etc.",
                        },
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "required": ["name", "entity_type"],
                },
            },
            "relationships": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "source_entity": {
                            "type": "string",
                            "description": "Name of the source entity (must match an entity name above)",
                        },
                        "target_entity": {
                            "type": "string",
                            "description": "Name of the target entity (must match an entity name above)",
                        },
                        "relationship_type": {
                            "type": "string",
                            "enum": [
                                "participated_in",
                                "decided",
                                "owns",
                                "relates_to",
                                "mentioned_in",
                                "reported_to",
                                "collaborated_on",
                                "approved",
                                "created",
                                "assigned_to",
                            ],
                        },
                        "properties": {"type": "object"},
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "required": ["source_entity", "target_entity", "relationship_type"],
                },
            },
        },
        "required": ["entities", "relationships"],
    },
}


class EntityExtractionService:
    """Extract entities and relationships from ingested content using LLM."""

    def __init__(
        self,
        graph_service: GraphService | None = None,
        anthropic_client: AsyncAnthropic | None = None,
    ) -> None:
        from src.core.config import settings

        self._graph_service = graph_service or GraphService()
        self._client = anthropic_client or AsyncAnthropic(api_key=settings.anthropic_api_key)

    async def extract_from_source(
        self,
        session: AsyncSession,
        org_id: str,
        ingestion_source_id: str,
    ) -> ExtractionResult:
        """Extract entities and relationships from an ingestion source.

        Loads the source, sanitizes content, calls LLM, stores results,
        and marks the source as processed.
        """
        log = logger.bind(org_id=org_id, ingestion_source_id=ingestion_source_id)

        # Load ingestion source
        stmt = select(IngestionSource).where(
            IngestionSource.id == ingestion_source_id,
            IngestionSource.org_id == org_id,
        )
        result = await session.execute(stmt)
        source = result.scalar_one_or_none()

        if source is None:
            log.error("ingestion_source_not_found")
            return ExtractionResult(entities=[], relationships=[], source_id=ingestion_source_id)

        if not source.raw_content:
            log.debug("no_content_to_extract")
            source.processed = True
            await _update_processing_status(org_id, ingestion_source_id, ProcessingStatus.completed)
            return ExtractionResult(entities=[], relationships=[], source_id=ingestion_source_id)

        # Layer 1: Sanitize content
        sanitized = sanitize_for_extraction(source.raw_content)
        if not sanitized:
            log.debug("no_content_after_sanitization")
            source.processed = True
            await _update_processing_status(org_id, ingestion_source_id, ProcessingStatus.completed)
            return ExtractionResult(entities=[], relationships=[], source_id=ingestion_source_id)

        # Determine source type for prompt context
        source_type = source.source_type.value if source.source_type else "document"

        # Layer 2: Build prompt with <user_content> isolation
        messages = build_extraction_prompt(sanitized, source_type)

        # --- Stage: extracting_entities ---
        await _update_processing_status(org_id, ingestion_source_id, ProcessingStatus.extracting_entities)

        # Call LLM for extraction
        log.info("llm_extraction_started", model=EXTRACTION_MODEL)
        try:
            message = await self._client.messages.create(
                model=EXTRACTION_MODEL,
                max_tokens=MAX_TOKENS,
                tools=[EXTRACTION_TOOL],
                tool_choice={"type": "tool", "name": "store_extracted_entities"},
                system=EXTRACTION_SYSTEM_PROMPT,
                messages=messages,
            )
        except Exception as exc:
            log.error("llm_extraction_failed", error_type=type(exc).__name__, error=str(exc))
            raise RuntimeError(f"Entity extraction failed (Claude API): {type(exc).__name__}: {exc}") from exc

        # Log cost tracking
        log.info(
            "llm_extraction_call",
            model=EXTRACTION_MODEL,
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
        )

        # Parse tool_use response
        extracted_entities, extracted_relationships = self._parse_extraction_response(message, log)

        if not extracted_entities:
            log.debug("no_entities_extracted")
            source.processed = True
            await _update_processing_status(org_id, ingestion_source_id, ProcessingStatus.completed)
            return ExtractionResult(
                entities=extracted_entities,
                relationships=extracted_relationships,
                source_id=ingestion_source_id,
            )

        # --- Stage: generating_embeddings ---
        await _update_processing_status(org_id, ingestion_source_id, ProcessingStatus.generating_embeddings)

        # Store entities with embeddings
        entities, name_to_id = await self._graph_service.store_extracted_entities(
            session, org_id, extracted_entities, ingestion_source_id
        )

        log.info(
            "embedding_call",
            model="text-embedding-3-small",
            entity_count=len(entities),
        )

        # Store relationships
        relationships = await self._graph_service.store_extracted_relationships(
            session, org_id, extracted_relationships, name_to_id
        )

        # Mark source as processed
        source.processed = True
        await _update_processing_status(org_id, ingestion_source_id, ProcessingStatus.completed)

        log.info(
            "extraction_complete",
            entities_extracted=len(entities),
            relationships_extracted=len(relationships),
        )

        return ExtractionResult(
            entities=extracted_entities,
            relationships=extracted_relationships,
            source_id=ingestion_source_id,
            entities_stored=len(entities),
            relationships_stored=len(relationships),
        )

    def _parse_extraction_response(
        self, message: Any, log: Any
    ) -> tuple[list[ExtractedEntity], list[ExtractedRelationship]]:
        """Parse the Anthropic tool_use response into typed extraction data."""
        entities: list[ExtractedEntity] = []
        relationships: list[ExtractedRelationship] = []

        for block in message.content:
            if block.type == "tool_use":
                data = block.input

                # Parse entities
                for entity_data in data.get("entities", []):
                    entity_type = entity_data.get("entity_type", "")
                    if entity_type not in VALID_ENTITY_TYPES:
                        log.warning(
                            "invalid_entity_type",
                            entity_type=entity_type,
                            entity_name=entity_data.get("name", "unknown"),
                        )
                        continue

                    entities.append(
                        ExtractedEntity(
                            name=entity_data["name"],
                            entity_type=EntityType(entity_type),
                            description=entity_data.get("description"),
                            properties=entity_data.get("properties"),
                            confidence=entity_data.get("confidence"),
                        )
                    )

                # Parse relationships
                for rel_data in data.get("relationships", []):
                    relationships.append(
                        ExtractedRelationship(
                            source_entity=rel_data["source_entity"],
                            target_entity=rel_data["target_entity"],
                            relationship_type=rel_data["relationship_type"],
                            properties=rel_data.get("properties"),
                            confidence=rel_data.get("confidence"),
                        )
                    )

                break  # Only process first tool_use block

        return entities, relationships
