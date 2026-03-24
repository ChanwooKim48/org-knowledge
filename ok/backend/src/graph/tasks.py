"""Background job definitions for the graph module."""

from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy import text

from src.core.worker import job_logger

logger = structlog.get_logger()


async def extract_entities(ctx: dict[str, Any], org_id: str, ingestion_source_id: str) -> dict[str, Any]:
    """Extract entities and relationships from an ingestion source.

    Loads content, sanitizes, calls Claude Haiku for entity extraction,
    generates OpenAI embeddings, and stores results in the knowledge graph.
    """
    from src.core.database import async_session
    from src.graph.extraction import EntityExtractionService

    log = job_logger(ctx, org_id, "extract_entities")
    log.info("job_started", ingestion_source_id=ingestion_source_id)

    if async_session is None:
        log.error("database_not_configured")
        raise RuntimeError("Database is not configured")

    try:
        async with async_session() as session:
            # Set RLS context for tenant isolation
            await session.execute(text(f"SET app.current_org_id = '{org_id}'"))

            service = EntityExtractionService()
            result = await service.extract_from_source(session, org_id, ingestion_source_id)

            await session.commit()

        log.info(
            "job_completed",
            ingestion_source_id=ingestion_source_id,
            entities_extracted=result.entities_stored,
            relationships_extracted=result.relationships_stored,
        )
        return {
            "status": "completed",
            "entities_extracted": result.entities_stored,
            "relationships_extracted": result.relationships_stored,
        }

    except Exception as exc:
        log.error(
            "job_failed",
            error_type=type(exc).__name__,
            error=str(exc),
            ingestion_source_id=ingestion_source_id,
        )
        try:
            await _mark_source_processed_with_error(org_id, ingestion_source_id, str(exc))
        except Exception:
            log.exception("failed_to_mark_source_error")
        return {"status": "failed", "error": str(exc)}


async def resolve_entities(ctx: dict[str, Any], org_id: str) -> dict[str, Any]:
    """Run entity resolution and deduplication for an organization.

    Finds candidate duplicates, auto-merges high confidence pairs,
    flags medium confidence for admin review, skips low confidence.
    """
    from src.core.database import async_session
    from src.graph.resolution import EntityResolutionService

    log = job_logger(ctx, org_id, "resolve_entities")
    log.info("job_started")

    if async_session is None:
        log.error("database_not_configured")
        raise RuntimeError("Database is not configured")

    try:
        async with async_session() as session:
            await session.execute(text(f"SET app.current_org_id = '{org_id}'"))

            service = EntityResolutionService()
            result = await service.resolve_for_org(session, org_id)

            await session.commit()

        log.info(
            "job_completed",
            auto_merged=result.auto_merged,
            flagged_for_review=result.flagged_for_review,
            skipped=result.skipped,
            candidates_found=result.candidates_found,
        )
        return {
            "status": "completed",
            "auto_merged": result.auto_merged,
            "flagged_for_review": result.flagged_for_review,
            "skipped": result.skipped,
        }

    except Exception as exc:
        log.error("job_failed", error_type=type(exc).__name__, error=str(exc))
        raise


async def _mark_source_processed_with_error(org_id: str, ingestion_source_id: str, error: str) -> None:
    """Mark an ingestion source as failed using raw SQL to avoid ORM model resolution issues."""
    from src.core.database import async_session

    if async_session is None:
        return

    async with async_session() as session:
        await session.execute(text(f"SET app.current_org_id = '{org_id}'"))
        await session.execute(
            text(
                "UPDATE ingestion_sources "
                "SET processed = true, "
                "    processing_status = 'failed', "
                "    metadata = jsonb_set(COALESCE(metadata, '{}'), '{extraction_error}', to_jsonb(CAST(:error AS text))) "
                "WHERE id = :id AND org_id = :org_id"
            ),
            {"error": error, "id": ingestion_source_id, "org_id": org_id},
        )
        await session.commit()
