"""Shared utilities for ARQ background jobs."""

from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger()

# Queue name constants
QUEUE_DEFAULT = "default"
QUEUE_PRIORITY = "priority"
QUEUE_BULK = "bulk"


def job_logger(ctx: dict[str, Any], org_id: str, job_name: str) -> structlog.stdlib.BoundLogger:
    """Create a structured logger bound with job context."""
    return logger.bind(  # type: ignore[no-any-return]
        org_id=org_id,
        job_name=job_name,
        job_id=ctx.get("job_id", "unknown"),
        job_try=ctx.get("job_try", 1),
    )
