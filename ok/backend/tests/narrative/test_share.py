"""Tests for narrative share link service methods."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.narrative.exceptions import NarrativeNotFoundError
from src.narrative.models import NarrativeResponse, Query
from src.narrative.service import NarrativeService


@pytest.fixture
def service():
    return NarrativeService(traversal_service=AsyncMock(), embedding_service=AsyncMock())


class TestCreateShareLink:
    @pytest.mark.asyncio
    async def test_generates_share_token(self, service):
        """Should generate a CUID2 share token and return share_url."""
        nr = MagicMock(spec=NarrativeResponse)
        nr.id = "nr1"
        nr.share_token = None  # No existing token

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = nr
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.create_share_link(session, "org1", "nr1")

        assert result["share_url"].startswith("/shared/")
        assert nr.share_token is not None
        session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_reuses_existing_token(self, service):
        """If share_token already exists, should reuse it without generating new one."""
        nr = MagicMock(spec=NarrativeResponse)
        nr.id = "nr1"
        nr.share_token = "existing_token_123"

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = nr
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.create_share_link(session, "org1", "nr1")

        assert result["share_url"] == "/shared/existing_token_123"
        session.flush.assert_not_called()

    @pytest.mark.asyncio
    async def test_404_for_nonexistent_narrative(self, service):
        """Should raise NarrativeNotFoundError if narrative doesn't exist."""
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(NarrativeNotFoundError):
            await service.create_share_link(session, "org1", "nonexistent")


class TestGetSharedNarrative:
    @pytest.mark.asyncio
    async def test_returns_shared_narrative(self, service):
        """Should return full narrative data for valid share token + org match."""
        now = datetime.now(UTC)
        nr = MagicMock(spec=NarrativeResponse)
        nr.id = "nr1"
        nr.narrative_text = "The story of the claims team..."
        nr.sources = [{"ingestion_source_id": "s1", "citation_number": 1, "snippet": "test"}]
        nr.entities_referenced = [{"entity_id": "e1", "name": "Park", "entity_type": "person"}]
        nr.created_at = now

        q = MagicMock(spec=Query)
        q.id = "q1"
        q.org_id = "org1"

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.first.return_value = (nr, q)
        session.execute = AsyncMock(return_value=mock_result)

        result = await service.get_shared_narrative(session, "org1", "valid_token")

        assert result["narrative_text"] == "The story of the claims team..."
        assert result["query_id"] == "q1"
        assert len(result["sources"]) == 1

    @pytest.mark.asyncio
    async def test_404_for_wrong_org(self, service):
        """Should raise NarrativeNotFoundError if org doesn't match (don't leak existence)."""
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.first.return_value = None  # org_id mismatch filtered by query
        session.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(NarrativeNotFoundError):
            await service.get_shared_narrative(session, "wrong_org", "valid_token")

    @pytest.mark.asyncio
    async def test_404_for_invalid_token(self, service):
        """Should raise NarrativeNotFoundError for non-existent token."""
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.first.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(NarrativeNotFoundError):
            await service.get_shared_narrative(session, "org1", "bogus_token")
