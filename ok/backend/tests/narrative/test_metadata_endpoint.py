"""Tests for the narrative metadata endpoint."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.narrative.exceptions import NarrativeNotFoundError
from src.narrative.schemas import NarrativeMetadataResponse
from src.narrative.service import NarrativeService


@pytest.fixture
def narrative_service() -> NarrativeService:
    return NarrativeService(
        traversal_service=MagicMock(),
        embedding_service=MagicMock(),
    )


@pytest.fixture
def mock_narrative_response() -> MagicMock:
    response = MagicMock()
    response.id = "nr-123"
    response.org_id = "org-1"
    response.sources = [
        {"ingestion_source_id": "src-1", "citation_number": 1, "snippet": "The policy was changed"},
        {"ingestion_source_id": "src-2", "citation_number": 2, "snippet": "Due to regulations"},
    ]
    response.entities_referenced = [
        {"entity_id": "ent-1", "name": "Park Sunwoo", "entity_type": "person"},
        {"entity_id": "ent-2", "name": "Claims Project", "entity_type": "project"},
    ]
    return response


@pytest.fixture
def mock_ingestion_sources() -> list[MagicMock]:
    src1 = MagicMock()
    src1.id = "src-1"
    src1.source_type = MagicMock(value="slack")
    src1.metadata_ = {
        "channel_name": "claims-ops",
        "participants": ["Park Sunwoo", "Kim Jiyeon"],
        "timestamp": "2026-03-05T10:00:00+00:00",
    }
    src1.created_at = datetime(2026, 3, 5, tzinfo=UTC)

    src2 = MagicMock()
    src2.id = "src-2"
    src2.source_type = MagicMock(value="email")
    src2.metadata_ = {
        "subject": "Risk Model Update",
        "author": "Lee Dongho",
        "timestamp": "2026-02-28T14:30:00+00:00",
    }
    src2.created_at = datetime(2026, 2, 28, tzinfo=UTC)

    return [src1, src2]


@pytest.fixture
def mock_entities() -> list[MagicMock]:
    ent1 = MagicMock()
    ent1.id = "ent-1"
    ent1.name = "Park Sunwoo"
    ent1.entity_type = MagicMock(value="person")
    ent1.description = "VP of Claims Operations"

    ent2 = MagicMock()
    ent2.id = "ent-2"
    ent2.name = "Claims Project"
    ent2.entity_type = MagicMock(value="project")
    ent2.description = "Automated claims processing initiative"

    return [ent1, ent2]


class TestGetNarrativeMetadata:
    @pytest.mark.asyncio
    async def test_returns_enriched_sources_and_entities(
        self,
        narrative_service: NarrativeService,
        mock_narrative_response: MagicMock,
        mock_ingestion_sources: list[MagicMock],
        mock_entities: list[MagicMock],
    ) -> None:
        session = AsyncMock()

        # Mock the queries
        narrative_result = MagicMock()
        narrative_result.scalar_one_or_none.return_value = mock_narrative_response

        sources_result = MagicMock()
        sources_result.scalars.return_value.all.return_value = mock_ingestion_sources

        entities_result = MagicMock()
        entities_result.scalars.return_value.all.return_value = mock_entities

        session.execute = AsyncMock(side_effect=[narrative_result, sources_result, entities_result])

        result = await narrative_service.get_narrative_metadata(session, "org-1", "nr-123")

        assert isinstance(result, NarrativeMetadataResponse)
        assert len(result.sources) == 2
        assert len(result.entities) == 2

        # Check source enrichment
        assert result.sources[0].source_type == "slack"
        assert result.sources[0].title == "claims-ops"
        assert result.sources[0].people == ["Park Sunwoo", "Kim Jiyeon"]
        assert result.sources[0].citation_number == 1

        assert result.sources[1].source_type == "email"
        assert result.sources[1].title == "Risk Model Update"
        assert result.sources[1].people == ["Lee Dongho"]
        assert result.sources[1].citation_number == 2

        # Check entity enrichment
        assert result.entities[0].entity_id == "ent-1"
        assert result.entities[0].name == "Park Sunwoo"
        assert result.entities[0].description == "VP of Claims Operations"

        assert result.entities[1].entity_id == "ent-2"
        assert result.entities[1].entity_type == "project"
        assert result.entities[1].description == "Automated claims processing initiative"

    @pytest.mark.asyncio
    async def test_raises_not_found_for_missing_narrative(
        self,
        narrative_service: NarrativeService,
    ) -> None:
        session = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=result)

        with pytest.raises(NarrativeNotFoundError):
            await narrative_service.get_narrative_metadata(session, "org-1", "missing-id")

    @pytest.mark.asyncio
    async def test_handles_empty_sources_and_entities(
        self,
        narrative_service: NarrativeService,
    ) -> None:
        session = AsyncMock()
        narrative = MagicMock()
        narrative.id = "nr-empty"
        narrative.org_id = "org-1"
        narrative.sources = []
        narrative.entities_referenced = []

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = narrative
        session.execute = AsyncMock(return_value=result_mock)

        result = await narrative_service.get_narrative_metadata(session, "org-1", "nr-empty")

        assert result.sources == []
        assert result.entities == []

    @pytest.mark.asyncio
    async def test_handles_missing_metadata_fields_gracefully(
        self,
        narrative_service: NarrativeService,
    ) -> None:
        session = AsyncMock()

        narrative = MagicMock()
        narrative.id = "nr-sparse"
        narrative.org_id = "org-1"
        narrative.sources = [
            {"ingestion_source_id": "src-x", "citation_number": 1, "snippet": "text"},
        ]
        narrative.entities_referenced = []

        # Source with empty metadata
        src = MagicMock()
        src.id = "src-x"
        src.source_type = MagicMock(value="upload")
        src.metadata_ = {}
        src.created_at = datetime(2026, 1, 1, tzinfo=UTC)

        narrative_result = MagicMock()
        narrative_result.scalar_one_or_none.return_value = narrative

        sources_result = MagicMock()
        sources_result.scalars.return_value.all.return_value = [src]

        session.execute = AsyncMock(side_effect=[narrative_result, sources_result])

        result = await narrative_service.get_narrative_metadata(session, "org-1", "nr-sparse")

        assert len(result.sources) == 1
        assert result.sources[0].title == "upload source"
        assert result.sources[0].people == []
        assert result.sources[0].source_type == "upload"
