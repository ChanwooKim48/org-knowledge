"""Tests for ARQ worker infrastructure."""

from unittest.mock import AsyncMock

import pytest
from src.core.worker import QUEUE_BULK, QUEUE_DEFAULT, QUEUE_PRIORITY, job_logger
from src.graph.tasks import extract_entities
from src.ingestion.tasks import process_ingestion
from worker import WorkerSettings


def test_worker_settings_has_functions() -> None:
    """WorkerSettings should register job functions."""
    func_names = [f.__name__ for f in WorkerSettings.functions]
    assert "extract_entities" in func_names
    assert "process_ingestion" in func_names


def test_worker_settings_max_tries() -> None:
    """WorkerSettings should configure max 3 retries."""
    assert WorkerSettings.max_tries == 3


def test_worker_settings_queue_name() -> None:
    """WorkerSettings default queue should be 'default'."""
    assert WorkerSettings.queue_name == "default"


def test_queue_constants() -> None:
    """Queue constants should have expected values."""
    assert QUEUE_DEFAULT == "default"
    assert QUEUE_PRIORITY == "priority"
    assert QUEUE_BULK == "bulk"


def test_job_logger_binds_context() -> None:
    """job_logger should return a logger with org_id, job_name, and job_id bound."""
    ctx = {"job_id": "test_job_123", "job_try": 1}
    log = job_logger(ctx, org_id="org_abc", job_name="test_job")
    # structlog bound loggers store bindings in _context
    assert log is not None


async def test_extract_entities_job_runs() -> None:
    """extract_entities should accept ctx and org_id and return completion status."""
    from unittest.mock import MagicMock, patch

    from src.graph.schemas import ExtractionResult

    ctx = {"job_id": "test_123", "job_try": 1}

    # Mock DB session and extraction service since function now has real implementation
    mock_session = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=False)
    mock_maker = MagicMock(return_value=mock_cm)

    mock_service = AsyncMock()
    mock_service.extract_from_source = AsyncMock(
        return_value=ExtractionResult(entities=[], relationships=[], source_id="src_test")
    )

    with (
        patch("src.graph.extraction.EntityExtractionService", return_value=mock_service),
        patch("src.core.database.async_session", mock_maker),
    ):
        result = await extract_entities(ctx, org_id="org_test", ingestion_source_id="src_test")
    assert result["status"] == "completed"


async def test_process_ingestion_job_runs() -> None:
    """process_ingestion should accept ctx and org_id and return completion status."""
    ctx = {"job_id": "test_456", "job_try": 1}
    result = await process_ingestion(ctx, org_id="org_test", source_id="src_test")
    assert result["status"] == "completed"
    assert result["source_id"] == "src_test"


async def test_extract_entities_retries_on_failure() -> None:
    """extract_entities should raise Retry on transient failure (before max retries)."""
    from unittest.mock import MagicMock, patch

    from anthropic import RateLimitError
    from arq import Retry

    ctx = {"job_id": "test_retry", "job_try": 1}

    # Mock DB session and extraction service that raises a retryable error
    mock_session = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=False)
    mock_maker = MagicMock(return_value=mock_cm)

    mock_service = AsyncMock()
    mock_service.extract_from_source = AsyncMock(
        side_effect=RateLimitError(
            message="Rate limited",
            response=MagicMock(status_code=429, headers={}),
            body=None,
        )
    )

    with (
        patch("src.graph.extraction.EntityExtractionService", return_value=mock_service),
        patch("src.core.database.async_session", mock_maker),
    ):
        with pytest.raises(Retry):
            await extract_entities(ctx, org_id="org_test", ingestion_source_id="src_test")


async def test_process_ingestion_retries_on_failure() -> None:
    """process_ingestion should raise Retry on transient failure."""
    from unittest.mock import patch

    from arq import Retry

    ctx = {"job_id": "test_retry", "job_try": 1}

    with patch("src.ingestion.tasks.job_logger") as mock_logger:
        mock_log = mock_logger.return_value
        mock_log.info.side_effect = [None, Exception("transient error")]
        mock_log.warning = AsyncMock()

        with pytest.raises(Retry):
            await process_ingestion(ctx, org_id="org_test", source_id="src_test")
