"""Tests for graph service (entity and relationship persistence)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from src.graph.models import EntityType
from src.graph.schemas import ExtractedEntity, ExtractedRelationship
from src.graph.service import GraphService


class TestStoreExtractedEntities:
    @pytest.fixture
    def mock_embedding_service(self) -> AsyncMock:
        svc = AsyncMock()
        # Return 1536-dim mock embeddings
        svc.generate_embeddings_batch = AsyncMock(return_value=[[0.1] * 1536, [0.2] * 1536])
        return svc

    @pytest.fixture
    def graph_service(self, mock_embedding_service: AsyncMock) -> GraphService:
        return GraphService(embedding_service=mock_embedding_service)

    async def test_store_entities_creates_records(self, graph_service: GraphService) -> None:
        session = MagicMock()
        session.flush = AsyncMock()
        session.add = MagicMock()

        entities_data = [
            ExtractedEntity(
                name="Park Sunwoo",
                entity_type=EntityType.person,
                description="VP Claims",
                confidence=0.95,
            ),
            ExtractedEntity(name="Project Atlas", entity_type=EntityType.project, description="Claims review"),
        ]

        entities, name_to_id = await graph_service.store_extracted_entities(
            session, "org_test", entities_data, "src_123"
        )

        assert len(entities) == 2
        assert entities[0].name == "Park Sunwoo"
        assert entities[0].entity_type == EntityType.person
        assert entities[0].org_id == "org_test"
        assert entities[0].description == "VP Claims"
        assert entities[0].confidence_score == 0.95
        assert entities[0].embedding == [0.1] * 1536
        assert entities[0].first_seen_at is not None
        assert entities[0].last_seen_at is not None

        # Verify name_to_id mapping
        assert "Park Sunwoo" in name_to_id
        assert "Project Atlas" in name_to_id
        assert name_to_id["Park Sunwoo"] == entities[0].id
        assert name_to_id["Project Atlas"] == entities[1].id

        # Verify session.add called for entities + entity_sources (2 + 2 = 4)
        assert session.add.call_count == 4
        session.flush.assert_called_once()

    async def test_store_empty_entities(self, graph_service: GraphService) -> None:
        session = MagicMock()
        entities, name_to_id = await graph_service.store_extracted_entities(session, "org_test", [], "src_123")
        assert entities == []
        assert name_to_id == {}

    async def test_store_entities_generates_embeddings(
        self, graph_service: GraphService, mock_embedding_service: AsyncMock
    ) -> None:
        session = MagicMock()
        session.flush = AsyncMock()
        session.add = MagicMock()

        entities_data = [
            ExtractedEntity(name="Person A", entity_type=EntityType.person, description="A person"),
            ExtractedEntity(name="Project B", entity_type=EntityType.project),
        ]

        await graph_service.store_extracted_entities(session, "org_test", entities_data, "src_123")

        mock_embedding_service.generate_embeddings_batch.assert_called_once_with(["Person A — A person", "Project B"])


class TestStoreExtractedRelationships:
    @pytest.fixture
    def graph_service(self) -> GraphService:
        return GraphService(embedding_service=AsyncMock())

    async def test_store_relationships_creates_records(self, graph_service: GraphService) -> None:
        session = MagicMock()
        name_to_id = {"Person A": "id1", "Project B": "id2"}

        relationships_data = [
            ExtractedRelationship(
                source_entity="Person A",
                target_entity="Project B",
                relationship_type="owns",
                confidence=0.85,
            ),
        ]

        relationships = await graph_service.store_extracted_relationships(
            session, "org_test", relationships_data, name_to_id
        )

        assert len(relationships) == 1
        assert relationships[0].source_entity_id == "id1"
        assert relationships[0].target_entity_id == "id2"
        assert relationships[0].relationship_type == "owns"
        assert relationships[0].confidence_score == 0.85
        assert relationships[0].org_id == "org_test"

    async def test_store_relationships_skips_missing_entities(self, graph_service: GraphService) -> None:
        session = MagicMock()
        name_to_id = {"Person A": "id1"}  # Project B is missing

        relationships_data = [
            ExtractedRelationship(
                source_entity="Person A",
                target_entity="Project B",  # Not in name_to_id
                relationship_type="owns",
            ),
        ]

        relationships = await graph_service.store_extracted_relationships(
            session, "org_test", relationships_data, name_to_id
        )

        assert len(relationships) == 0

    async def test_store_empty_relationships(self, graph_service: GraphService) -> None:
        session = MagicMock()
        relationships = await graph_service.store_extracted_relationships(session, "org_test", [], {})
        assert relationships == []

    async def test_store_multiple_relationships(self, graph_service: GraphService) -> None:
        session = MagicMock()
        name_to_id = {"A": "id1", "B": "id2", "C": "id3"}

        relationships_data = [
            ExtractedRelationship(source_entity="A", target_entity="B", relationship_type="owns"),
            ExtractedRelationship(source_entity="A", target_entity="C", relationship_type="decided"),
            ExtractedRelationship(source_entity="B", target_entity="C", relationship_type="relates_to"),
        ]

        relationships = await graph_service.store_extracted_relationships(
            session, "org_test", relationships_data, name_to_id
        )

        assert len(relationships) == 3
