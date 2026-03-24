"""Tests for query history service methods."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.narrative.models import NarrativeResponse, Query
from src.narrative.service import NarrativeService


@pytest.fixture
def service():
    return NarrativeService(traversal_service=AsyncMock(), embedding_service=AsyncMock())


def _make_query(
    id: str,
    org_id: str = "org1",
    query_text: str = "Test query",
    thread_id: str | None = None,
    response_mode: str = "standard",
    created_at: datetime | None = None,
) -> MagicMock:
    q = MagicMock(spec=Query)
    q.id = id
    q.org_id = org_id
    q.query_text = query_text
    q.thread_id = thread_id
    q.response_mode = response_mode
    q.created_at = created_at or datetime.now(UTC)
    return q


_UNSET = object()


def _make_narrative(
    id: str,
    query_id: str,
    narrative_text: str = "Test narrative response",
    sources: list | None | object = _UNSET,
    entities_referenced: list | None = None,
    share_token: str | None = None,
    created_at: datetime | None = None,
) -> MagicMock:
    nr = MagicMock(spec=NarrativeResponse)
    nr.id = id
    nr.query_id = query_id
    nr.narrative_text = narrative_text
    if sources is _UNSET:
        nr.sources = [{"ingestion_source_id": "s1", "citation_number": 1, "snippet": "test"}]
    else:
        nr.sources = sources
    nr.entities_referenced = entities_referenced or []
    nr.share_token = share_token
    nr.created_at = created_at or datetime.now(UTC)
    return nr


class TestGetQueryHistory:
    @pytest.mark.asyncio
    async def test_returns_root_queries_only(self, service):
        """Only root queries (thread_id IS NULL) should be returned."""
        now = datetime.now(UTC)
        q1 = _make_query("q1", query_text="Root query", created_at=now)
        nr1 = _make_narrative("nr1", "q1")

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(q1, nr1)]
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query_history(session, "org1")

        assert result["has_more"] is False
        assert len(result["items"]) == 1
        assert result["items"][0]["id"] == "q1"
        assert result["items"][0]["query_text"] == "Root query"
        assert result["items"][0]["thread_id"] == "q1"

    @pytest.mark.asyncio
    async def test_cursor_pagination(self, service):
        """When more items exist than limit, has_more should be True with next_cursor."""
        now = datetime.now(UTC)
        items = []
        for i in range(3):
            q = _make_query(f"q{i}", query_text=f"Query {i}", created_at=now - timedelta(hours=i))
            nr = _make_narrative(f"nr{i}", f"q{i}")
            items.append((q, nr))

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = items  # 3 items returned for limit=2 (+1 extra)
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query_history(session, "org1", limit=2)

        assert result["has_more"] is True
        assert len(result["items"]) == 2
        assert result["next_cursor"] is not None

    @pytest.mark.asyncio
    async def test_empty_history(self, service):
        """Empty history should return empty items with no cursor."""
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query_history(session, "org1")

        assert result["items"] == []
        assert result["has_more"] is False
        assert result["next_cursor"] is None

    @pytest.mark.asyncio
    async def test_source_count_from_sources_jsonb(self, service):
        """source_count should reflect the length of the sources JSONB array."""
        q = _make_query("q1")
        nr = _make_narrative(
            "nr1", "q1",
            sources=[
                {"ingestion_source_id": "s1", "citation_number": 1, "snippet": "a"},
                {"ingestion_source_id": "s2", "citation_number": 2, "snippet": "b"},
                {"ingestion_source_id": "s3", "citation_number": 3, "snippet": "c"},
            ],
        )

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(q, nr)]
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query_history(session, "org1")

        assert result["items"][0]["source_count"] == 3

    @pytest.mark.asyncio
    async def test_narrative_preview_truncation(self, service):
        """narrative_preview should be truncated to 200 characters."""
        q = _make_query("q1")
        long_text = "A" * 300
        nr = _make_narrative("nr1", "q1", narrative_text=long_text)

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(q, nr)]
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query_history(session, "org1")

        assert len(result["items"][0]["narrative_preview"]) == 200

    @pytest.mark.asyncio
    async def test_null_sources_returns_zero_count(self, service):
        """If sources is None, source_count should be 0."""
        q = _make_query("q1")
        nr = _make_narrative("nr1", "q1", sources=None)

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(q, nr)]
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_query_history(session, "org1")

        assert result["items"][0]["source_count"] == 0
