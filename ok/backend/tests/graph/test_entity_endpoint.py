"""Tests for the entity details endpoint."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.graph.exceptions import EntityNotFoundError
from src.graph.schemas import EntityDetailResponse
from src.graph.service import GraphService


@pytest.fixture
def graph_service() -> GraphService:
    return GraphService(embedding_service=MagicMock())


class TestGetEntityDetails:
    @pytest.mark.asyncio
    async def test_returns_entity_with_connections(
        self,
        graph_service: GraphService,
    ) -> None:
        session = AsyncMock()

        # Mock entity lookup
        entity = MagicMock()
        entity.id = "ent-1"
        entity.name = "Park Sunwoo"
        entity.entity_type = MagicMock(value="person")
        entity.description = "VP of Claims Operations"

        entity_result = MagicMock()
        entity_result.scalar_one_or_none.return_value = entity

        # Mock outbound relationships
        outbound_result = MagicMock()
        outbound_result.all.return_value = [
            ("ent-2", "Claims Team Weekly", MagicMock(value="event"), "participated_in"),
        ]

        # Mock inbound relationships
        inbound_result = MagicMock()
        inbound_result.all.return_value = [
            ("ent-3", "Claims Project", MagicMock(value="project"), "leads"),
        ]

        # Mock related narratives
        narratives_result = MagicMock()
        narratives_result.all.return_value = [
            ("q-1", "Why did we restructure?", datetime(2026, 3, 20, tzinfo=UTC)),
        ]

        session.execute = AsyncMock(
            side_effect=[entity_result, outbound_result, inbound_result, narratives_result]
        )

        result = await graph_service.get_entity_details(session, "org-1", "ent-1")

        assert isinstance(result, EntityDetailResponse)
        assert result.entity_id == "ent-1"
        assert result.name == "Park Sunwoo"
        assert result.entity_type == "person"
        assert result.description == "VP of Claims Operations"
        assert len(result.connected_entities) == 2
        assert result.connected_entities[0].name == "Claims Team Weekly"
        assert len(result.related_narratives) == 1
        assert result.related_narratives[0].query_text == "Why did we restructure?"

    @pytest.mark.asyncio
    async def test_raises_not_found_for_missing_entity(
        self,
        graph_service: GraphService,
    ) -> None:
        session = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=result)

        with pytest.raises(EntityNotFoundError):
            await graph_service.get_entity_details(session, "org-1", "missing-id")

    @pytest.mark.asyncio
    async def test_handles_no_connections(
        self,
        graph_service: GraphService,
    ) -> None:
        session = AsyncMock()

        entity = MagicMock()
        entity.id = "ent-lonely"
        entity.name = "Isolated Entity"
        entity.entity_type = MagicMock(value="decision")
        entity.description = None

        entity_result = MagicMock()
        entity_result.scalar_one_or_none.return_value = entity

        empty_result = MagicMock()
        empty_result.all.return_value = []

        session.execute = AsyncMock(
            side_effect=[entity_result, empty_result, empty_result, empty_result]
        )

        result = await graph_service.get_entity_details(session, "org-1", "ent-lonely")

        assert result.entity_id == "ent-lonely"
        assert result.connected_entities == []
        assert result.related_narratives == []
        assert result.description is None

    @pytest.mark.asyncio
    async def test_deduplicates_connected_entities(
        self,
        graph_service: GraphService,
    ) -> None:
        session = AsyncMock()

        entity = MagicMock()
        entity.id = "ent-1"
        entity.name = "Entity"
        entity.entity_type = MagicMock(value="person")
        entity.description = None

        entity_result = MagicMock()
        entity_result.scalar_one_or_none.return_value = entity

        # Same entity appears in both directions
        outbound_result = MagicMock()
        outbound_result.all.return_value = [
            ("ent-2", "Connected", MagicMock(value="project"), "works_on"),
        ]

        inbound_result = MagicMock()
        inbound_result.all.return_value = [
            ("ent-2", "Connected", MagicMock(value="project"), "assigned_to"),
        ]

        empty_result = MagicMock()
        empty_result.all.return_value = []

        session.execute = AsyncMock(
            side_effect=[entity_result, outbound_result, inbound_result, empty_result]
        )

        result = await graph_service.get_entity_details(session, "org-1", "ent-1")

        # Should only appear once despite being in both outbound and inbound
        assert len(result.connected_entities) == 1
        assert result.connected_entities[0].entity_id == "ent-2"
