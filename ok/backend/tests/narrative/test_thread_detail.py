"""Tests for thread detail service methods."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.narrative.exceptions import NarrativeNotFoundError
from src.narrative.models import NarrativeResponse, Query
from src.narrative.service import NarrativeService


@pytest.fixture
def service():
    return NarrativeService(traversal_service=AsyncMock(), embedding_service=AsyncMock())


class TestGetThreadDetail:
    @pytest.mark.asyncio
    async def test_returns_thread_qa_pairs_in_order(self, service):
        """Should return all Q&A pairs in chronological order."""
        now = datetime.now(UTC)

        root_q = MagicMock(spec=Query)
        root_q.id = "q1"
        root_q.org_id = "org1"
        root_q.query_text = "Why did we restructure?"
        root_q.thread_id = None
        root_q.response_mode = "standard"
        root_q.created_at = now - timedelta(hours=1)

        root_nr = MagicMock(spec=NarrativeResponse)
        root_nr.id = "nr1"
        root_nr.query_id = "q1"
        root_nr.narrative_text = "The restructuring happened..."
        root_nr.sources = [{"ingestion_source_id": "s1", "citation_number": 1, "snippet": "test"}]
        root_nr.entities_referenced = []
        root_nr.created_at = now - timedelta(hours=1)

        followup_q = MagicMock(spec=Query)
        followup_q.id = "q2"
        followup_q.org_id = "org1"
        followup_q.query_text = "Who was involved?"
        followup_q.thread_id = "q1"
        followup_q.response_mode = "standard"
        followup_q.created_at = now

        followup_nr = MagicMock(spec=NarrativeResponse)
        followup_nr.id = "nr2"
        followup_nr.query_id = "q2"
        followup_nr.narrative_text = "Park Sunwoo led the effort..."
        followup_nr.sources = []
        followup_nr.entities_referenced = [{"entity_id": "e1", "name": "Park Sunwoo", "entity_type": "person"}]
        followup_nr.created_at = now

        session = AsyncMock()

        # First call: verify root query exists
        root_result = MagicMock()
        root_result.scalar_one_or_none.return_value = root_q

        # Second call: load all thread Q&A pairs
        thread_result = MagicMock()
        thread_result.fetchall.return_value = [(root_q, root_nr), (followup_q, followup_nr)]

        session.execute = AsyncMock(side_effect=[root_result, thread_result])

        result = await service.get_thread_detail(session, "org1", "q1")

        assert result["thread_id"] == "q1"
        assert len(result["queries"]) == 2
        assert result["queries"][0]["query_text"] == "Why did we restructure?"
        assert result["queries"][1]["query_text"] == "Who was involved?"
        assert result["queries"][0]["narrative"]["narrative_text"] == "The restructuring happened..."
        assert result["queries"][1]["narrative"]["narrative_text"] == "Park Sunwoo led the effort..."

    @pytest.mark.asyncio
    async def test_404_for_nonexistent_thread(self, service):
        """Should raise NarrativeNotFoundError for non-existent thread."""
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(NarrativeNotFoundError):
            await service.get_thread_detail(session, "org1", "nonexistent")

    @pytest.mark.asyncio
    async def test_single_query_thread(self, service):
        """A thread with just the root query (no follow-ups) should work."""
        now = datetime.now(UTC)

        root_q = MagicMock(spec=Query)
        root_q.id = "q1"
        root_q.org_id = "org1"
        root_q.query_text = "Quick question"
        root_q.thread_id = None
        root_q.response_mode = "quick"
        root_q.created_at = now

        root_nr = MagicMock(spec=NarrativeResponse)
        root_nr.id = "nr1"
        root_nr.query_id = "q1"
        root_nr.narrative_text = "Quick answer"
        root_nr.sources = []
        root_nr.entities_referenced = []
        root_nr.created_at = now

        session = AsyncMock()
        root_result = MagicMock()
        root_result.scalar_one_or_none.return_value = root_q
        thread_result = MagicMock()
        thread_result.fetchall.return_value = [(root_q, root_nr)]
        session.execute = AsyncMock(side_effect=[root_result, thread_result])

        result = await service.get_thread_detail(session, "org1", "q1")

        assert len(result["queries"]) == 1
        assert result["queries"][0]["response_mode"] == "quick"
