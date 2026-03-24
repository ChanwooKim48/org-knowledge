"""Tests for graph module ARQ background jobs."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from anthropic import APITimeoutError, BadRequestError, RateLimitError
from arq import Retry
from openai import RateLimitError as OpenAIRateLimitError
from src.graph.schemas import ExtractionResult, ResolutionResult
from src.graph.tasks import extract_entities, resolve_entities


def _make_ctx(job_try: int = 1) -> dict:
    return {"job_id": "test_job_123", "job_try": job_try}


def _mock_session_maker() -> MagicMock:
    """Create a mock async_session context manager."""
    mock_session = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=False)
    mock_maker = MagicMock(return_value=mock_cm)
    return mock_maker, mock_session


class TestExtractEntitiesJob:
    async def test_successful_extraction(self) -> None:
        """Test successful entity extraction job."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.extract_from_source = AsyncMock(
            return_value=ExtractionResult(
                entities=[],
                relationships=[],
                source_id="src_123",
                entities_stored=3,
                relationships_stored=2,
            )
        )

        with (
            patch("src.graph.extraction.EntityExtractionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            result = await extract_entities(_make_ctx(), "org_test", "src_123")

        assert result["status"] == "completed"
        assert result["entities_extracted"] == 3
        assert result["relationships_extracted"] == 2
        mock_session.commit.assert_called_once()

    async def test_sets_rls_context(self) -> None:
        """Test that RLS context is set for tenant isolation."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.extract_from_source = AsyncMock(
            return_value=ExtractionResult(
                entities=[],
                relationships=[],
                source_id="src_123",
            )
        )

        with (
            patch("src.graph.extraction.EntityExtractionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            await extract_entities(_make_ctx(), "org_test", "src_123")

        # Verify SET app.current_org_id was called
        mock_session.execute.assert_called_once()
        call_args = mock_session.execute.call_args
        sql_text = str(call_args[0][0])
        assert "app.current_org_id" in sql_text

    async def test_retries_on_anthropic_rate_limit(self) -> None:
        """Test that RateLimitError triggers a retry."""
        mock_maker, mock_session = _mock_session_maker()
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
                await extract_entities(_make_ctx(job_try=1), "org_test", "src_123")

    async def test_retries_on_anthropic_timeout(self) -> None:
        """Test that APITimeoutError triggers a retry."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.extract_from_source = AsyncMock(side_effect=APITimeoutError(request=MagicMock()))

        with (
            patch("src.graph.extraction.EntityExtractionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            with pytest.raises(Retry):
                await extract_entities(_make_ctx(job_try=1), "org_test", "src_123")

    async def test_retries_on_openai_rate_limit(self) -> None:
        """Test that OpenAI RateLimitError triggers a retry."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.extract_from_source = AsyncMock(
            side_effect=OpenAIRateLimitError(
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
                await extract_entities(_make_ctx(job_try=1), "org_test", "src_123")

    async def test_no_retry_after_max_retries(self) -> None:
        """Test that max retries reached raises the original error."""
        mock_maker, mock_session = _mock_session_maker()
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
            with pytest.raises(RateLimitError):
                await extract_entities(_make_ctx(job_try=3), "org_test", "src_123")

    async def test_bad_request_marks_source_with_error(self) -> None:
        """Test that BadRequestError marks source as processed with error metadata."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.extract_from_source = AsyncMock(
            side_effect=BadRequestError(
                message="Invalid request",
                response=MagicMock(status_code=400, headers={}),
                body=None,
            )
        )

        with (
            patch("src.graph.extraction.EntityExtractionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
            patch("src.graph.tasks._mark_source_processed_with_error", new_callable=AsyncMock) as mock_mark,
        ):
            result = await extract_entities(_make_ctx(), "org_test", "src_123")

        assert result["status"] == "failed"
        mock_mark.assert_called_once()

    async def test_raises_on_missing_database(self) -> None:
        """Test that missing database config raises RuntimeError."""
        with patch("src.core.database.async_session", None):
            with pytest.raises(RuntimeError, match="Database is not configured"):
                await extract_entities(_make_ctx(), "org_test", "src_123")


class TestResolveEntitiesJob:
    async def test_successful_resolution(self) -> None:
        """Test successful entity resolution job."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.resolve_for_org = AsyncMock(
            return_value=ResolutionResult(
                org_id="org_test",
                candidates_found=5,
                auto_merged=2,
                flagged_for_review=1,
                skipped=2,
            )
        )

        with (
            patch("src.graph.resolution.EntityResolutionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            result = await resolve_entities(_make_ctx(), "org_test")

        assert result["status"] == "completed"
        assert result["auto_merged"] == 2
        assert result["flagged_for_review"] == 1
        assert result["skipped"] == 2
        mock_session.commit.assert_called_once()

    async def test_sets_rls_context(self) -> None:
        """Test that RLS context is set for tenant isolation."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.resolve_for_org = AsyncMock(return_value=ResolutionResult(org_id="org_test"))

        with (
            patch("src.graph.resolution.EntityResolutionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            await resolve_entities(_make_ctx(), "org_test")

        mock_session.execute.assert_called_once()
        call_args = mock_session.execute.call_args
        sql_text = str(call_args[0][0])
        assert "app.current_org_id" in sql_text

    async def test_retries_on_openai_rate_limit(self) -> None:
        """Test that OpenAI RateLimitError triggers a retry."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.resolve_for_org = AsyncMock(
            side_effect=OpenAIRateLimitError(
                message="Rate limited",
                response=MagicMock(status_code=429, headers={}),
                body=None,
            )
        )

        with (
            patch("src.graph.resolution.EntityResolutionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            with pytest.raises(Retry):
                await resolve_entities(_make_ctx(job_try=1), "org_test")

    async def test_retries_on_general_exception(self) -> None:
        """Test that general exceptions trigger retry."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.resolve_for_org = AsyncMock(side_effect=RuntimeError("DB timeout"))

        with (
            patch("src.graph.resolution.EntityResolutionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            with pytest.raises(Retry):
                await resolve_entities(_make_ctx(job_try=1), "org_test")

    async def test_no_retry_after_max_retries(self) -> None:
        """Test that max retries reached raises the original error."""
        mock_maker, mock_session = _mock_session_maker()
        mock_service = AsyncMock()
        mock_service.resolve_for_org = AsyncMock(side_effect=RuntimeError("DB timeout"))

        with (
            patch("src.graph.resolution.EntityResolutionService", return_value=mock_service),
            patch("src.core.database.async_session", mock_maker),
        ):
            with pytest.raises(RuntimeError, match="DB timeout"):
                await resolve_entities(_make_ctx(job_try=3), "org_test")

    async def test_raises_on_missing_database(self) -> None:
        """Test that missing database config raises RuntimeError."""
        with patch("src.core.database.async_session", None):
            with pytest.raises(RuntimeError, match="Database is not configured"):
                await resolve_entities(_make_ctx(), "org_test")
