"""Tests for GraphTraversalService."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from src.graph.traversal import GraphTraversalService


@pytest.fixture
def traversal_service():
    return GraphTraversalService()


def make_mock_entity(
    id: str,
    name: str,
    entity_type: str = "person",
    description: str | None = None,
):
    entity = MagicMock()
    entity.id = id
    entity.name = name
    entity.entity_type = MagicMock()
    entity.entity_type.value = entity_type
    entity.description = description
    entity.properties = None
    entity.embedding = [0.1] * 1536
    entity.merged_into_id = None
    return entity


def make_mock_relationship(
    id: str,
    source_entity_id: str,
    target_entity_id: str,
    relationship_type: str = "relates_to",
):
    rel = MagicMock()
    rel.id = id
    rel.source_entity_id = source_entity_id
    rel.target_entity_id = target_entity_id
    rel.relationship_type = relationship_type
    return rel


def make_mock_source(
    id: str,
    source_type: str = "slack",
    raw_content: str = "Some content",
    metadata_: dict | None = None,
):
    source = MagicMock()
    source.id = id
    source.source_type = MagicMock()
    source.source_type.value = source_type
    source.source_ref = None
    source.raw_content = raw_content
    source.metadata_ = metadata_ or {}
    return source


class TestFindSimilarEntities:
    @pytest.mark.asyncio
    async def test_returns_entity_dicts(self, traversal_service):
        mock_entity = make_mock_entity("e1", "Park Sunwoo", "person", "VP of Claims")

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_entity]
        mock_session.execute = AsyncMock(return_value=mock_result)

        result = await traversal_service.find_similar_entities(
            session=mock_session,
            org_id="org-1",
            query_embedding=[0.1] * 1536,
            limit=10,
        )

        assert len(result) == 1
        assert result[0]["id"] == "e1"
        assert result[0]["name"] == "Park Sunwoo"
        assert result[0]["entity_type"] == "person"

    @pytest.mark.asyncio
    async def test_empty_results(self, traversal_service):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        result = await traversal_service.find_similar_entities(
            session=mock_session,
            org_id="org-1",
            query_embedding=[0.1] * 1536,
        )

        assert result == []


class TestFindEntitiesByName:
    @pytest.mark.asyncio
    async def test_keyword_match(self, traversal_service):
        mock_entity = make_mock_entity("e1", "Claims Team", "project")

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_entity]
        mock_session.execute = AsyncMock(return_value=mock_result)

        result = await traversal_service.find_entities_by_name(
            session=mock_session,
            org_id="org-1",
            query_text="What about the Claims team?",
        )

        assert len(result) == 1
        assert result[0]["name"] == "Claims Team"

    @pytest.mark.asyncio
    async def test_short_words_filtered(self, traversal_service):
        mock_session = AsyncMock()

        result = await traversal_service.find_entities_by_name(
            session=mock_session,
            org_id="org-1",
            query_text="is it an",  # all words <= 2 chars
        )

        assert result == []
        # Should not execute query when all words filtered
        mock_session.execute.assert_not_called()


class TestTraverseNeighbors:
    @pytest.mark.asyncio
    async def test_empty_entity_ids(self, traversal_service):
        mock_session = AsyncMock()

        result = await traversal_service.traverse_neighbors(
            session=mock_session,
            org_id="org-1",
            entity_ids=[],
        )

        assert result == {"entities": [], "relationships": []}

    @pytest.mark.asyncio
    async def test_single_hop_traversal(self, traversal_service):
        mock_rel = make_mock_relationship("r1", "e1", "e2", "participated_in")
        mock_entity = make_mock_entity("e2", "Claims Review", "event")

        mock_session = AsyncMock()

        # First call: outbound relationships
        outbound_result = MagicMock()
        outbound_result.scalars.return_value.all.return_value = [mock_rel]

        # Second call: inbound relationships
        inbound_result = MagicMock()
        inbound_result.scalars.return_value.all.return_value = []

        # Third call: fetch new entities
        entity_result = MagicMock()
        entity_result.scalars.return_value.all.return_value = [mock_entity]

        mock_session.execute = AsyncMock(side_effect=[outbound_result, inbound_result, entity_result])

        result = await traversal_service.traverse_neighbors(
            session=mock_session,
            org_id="org-1",
            entity_ids=["e1"],
            max_hops=1,
        )

        assert len(result["entities"]) == 1
        assert result["entities"][0]["id"] == "e2"
        assert len(result["relationships"]) == 1


class TestFetchSourceContext:
    @pytest.mark.asyncio
    async def test_fetches_sources_for_entities(self, traversal_service):
        mock_source = make_mock_source("s1", "slack", "Discussion content", {"title": "#general"})

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_source]
        mock_session.execute = AsyncMock(return_value=mock_result)

        result = await traversal_service.fetch_source_context(
            session=mock_session,
            org_id="org-1",
            entity_ids=["e1"],
        )

        assert len(result) == 1
        assert result[0]["id"] == "s1"
        assert result[0]["source_type"] == "slack"

    @pytest.mark.asyncio
    async def test_empty_entity_ids(self, traversal_service):
        mock_session = AsyncMock()

        result = await traversal_service.fetch_source_context(
            session=mock_session,
            org_id="org-1",
            entity_ids=[],
        )

        assert result == []
