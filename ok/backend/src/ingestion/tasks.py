"""Background job definitions for the ingestion module."""

from __future__ import annotations

from typing import Any

import structlog
from arq import Retry

from src.core.redis import get_redis
from src.core.worker import QUEUE_DEFAULT, job_logger

logger = structlog.get_logger()

# Max retries for transient failures
MAX_RETRIES = 3
RETRY_BASE_DEFER_SECONDS = 30


async def enqueue_entity_extraction(org_id: str, ingestion_source_id: str) -> None:
    """Enqueue an entity extraction job for a processed ingestion source.

    Uses the extract_entities job defined in graph/tasks.py (Story 2.1).
    The job is a placeholder until Story 2.6 implements actual extraction.
    """
    from arq import ArqRedis

    redis = await get_redis()
    arq_redis = ArqRedis(redis.connection_pool)
    await arq_redis.enqueue_job(
        "extract_entities",
        org_id,
        ingestion_source_id,
        _queue_name=QUEUE_DEFAULT,
    )
    logger.info(
        "entity_extraction_enqueued",
        org_id=org_id,
        ingestion_source_id=ingestion_source_id,
    )


async def process_ingestion(ctx: dict[str, Any], org_id: str, source_id: str) -> dict[str, Any]:
    """Process an ingestion source for content extraction.

    Placeholder — actual processing logic will be added in Story 2.2+.
    """
    log = job_logger(ctx, org_id, "process_ingestion")
    log.info("job_started", source_id=source_id)

    try:
        # Placeholder: actual ingestion processing in Story 2.2+
        log.info("job_completed", source_id=source_id)
        return {"status": "completed", "source_id": source_id}
    except Exception:
        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
