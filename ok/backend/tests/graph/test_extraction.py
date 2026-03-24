"""Tests for entity extraction service."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from src.graph.extraction import VALID_ENTITY_TYPES, EntityExtractionService
from src.graph.models import EntityType
from src.graph.schemas import ExtractionResult
from src.ingestion.models import IngestionSource, SourceType


def _make_tool_use_block(entities: list, relationships: list) -> SimpleNamespace:
    """Create a mock tool_use content block."""
    return SimpleNamespace(
        type="tool_use",
        input={"entities": entities, "relationships": relationships},
    )


def _make_message_response(entities: list, relationships: list) -> SimpleNamespace:
    """Create a mock Anthropic message response."""
    return SimpleNamespace(
        content=[_make_tool_use_block(entities, relationships)],
        usage=SimpleNamespace(input_tokens=100, output_tokens=50),
    )


def _make_ingestion_source(
    org_id: str = "org_test",
    source_id: str = "src_123",
    raw_content: str = "Park Sunwoo discussed Project Atlas in the Q1 review.",
    source_type: SourceType = SourceType.slack,
    processed: bool = False,
) -> IngestionSource:
    """Create a mock IngestionSource."""
    source = MagicMock(spec=IngestionSource)
    source.id = source_id
    source.org_id = org_id
    source.raw_content = raw_content
    source.source_type = source_type
    source.processed = processed
    source.metadata_ = None
    return source


class TestEntityExtractionService:
    @pytest.fixture
    def mock_anthropic(self) -> AsyncMock:
        client = AsyncMock()
        return client

    @pytest.fixture
    def mock_graph_service(self) -> AsyncMock:
        service = AsyncMock()
        service.store_extracted_entities = AsyncMock(return_value=([], {}))
        service.store_extracted_relationships = AsyncMock(return_value=[])
        return service

    @pytest.fixture
    def extraction_service(self, mock_anthropic: AsyncMock, mock_graph_service: AsyncMock) -> EntityExtractionService:
        return EntityExtractionService(
            graph_service=mock_graph_service,
            anthropic_client=mock_anthropic,
        )

    async def test_extract_from_source_full_pipeline(
        self, extraction_service: EntityExtractionService, mock_anthropic: AsyncMock, mock_graph_service: AsyncMock
    ) -> None:
        """Test complete extraction pipeline: load → sanitize → LLM → store → mark processed."""
        source = _make_ingestion_source()

        # Mock DB session
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = source
        session.execute = AsyncMock(return_value=mock_result)

        # Mock LLM response
        entities = [
            {
                "name": "Park Sunwoo",
                "entity_type": "person",
                "description": "VP of Claims",
                "confidence": 0.95,
            },
            {
                "name": "Project Atlas",
                "entity_type": "project",
                "description": "Claims review project",
                "confidence": 0.9,
            },
        ]
        relationships = [
            {
                "source_entity": "Park Sunwoo",
                "target_entity": "Project Atlas",
                "relationship_type": "owns",
                "confidence": 0.85,
            },
        ]
        mock_anthropic.messages.create = AsyncMock(return_value=_make_message_response(entities, relationships))

        # Mock graph service returns
        mock_graph_service.store_extracted_entities = AsyncMock(
            return_value=([MagicMock(), MagicMock()], {"Park Sunwoo": "id1", "Project Atlas": "id2"})
        )
        mock_graph_service.store_extracted_relationships = AsyncMock(return_value=[MagicMock()])

        result = await extraction_service.extract_from_source(session, "org_test", "src_123")

        assert isinstance(result, ExtractionResult)
        assert len(result.entities) == 2
        assert len(result.relationships) == 1
        assert result.entities_stored == 2
        assert result.relationships_stored == 1
        assert source.processed is True

    async def test_extract_with_no_content(self, extraction_service: EntityExtractionService) -> None:
        """Test extraction with empty content marks source as processed."""
        source = _make_ingestion_source(raw_content="")

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = source
        session.execute = AsyncMock(return_value=mock_result)

        result = await extraction_service.extract_from_source(session, "org_test", "src_123")

        assert result.entities == []
        assert result.relationships == []
        assert source.processed is True

    async def test_extract_with_no_entities_found(
        self, extraction_service: EntityExtractionService, mock_anthropic: AsyncMock
    ) -> None:
        """Test extraction where LLM returns no entities (AC5)."""
        source = _make_ingestion_source(raw_content="Just a random string with no org knowledge.")

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = source
        session.execute = AsyncMock(return_value=mock_result)

        mock_anthropic.messages.create = AsyncMock(return_value=_make_message_response([], []))

        result = await extraction_service.extract_from_source(session, "org_test", "src_123")

        assert result.entities == []
        assert result.relationships == []
        assert result.entities_stored == 0
        assert source.processed is True

    async def test_extract_source_not_found(self, extraction_service: EntityExtractionService) -> None:
        """Test extraction when ingestion source doesn't exist."""
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        result = await extraction_service.extract_from_source(session, "org_test", "nonexistent")

        assert result.entities == []
        assert result.source_id == "nonexistent"

    async def test_extract_filters_invalid_entity_types(
        self, extraction_service: EntityExtractionService, mock_anthropic: AsyncMock, mock_graph_service: AsyncMock
    ) -> None:
        """Test that invalid entity types from LLM are filtered out."""
        source = _make_ingestion_source()

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = source
        session.execute = AsyncMock(return_value=mock_result)

        entities = [
            {"name": "Valid Person", "entity_type": "person"},
            {"name": "Invalid Type", "entity_type": "alien"},  # Invalid type
        ]
        mock_anthropic.messages.create = AsyncMock(return_value=_make_message_response(entities, []))
        mock_graph_service.store_extracted_entities = AsyncMock(return_value=([MagicMock()], {"Valid Person": "id1"}))

        result = await extraction_service.extract_from_source(session, "org_test", "src_123")

        assert len(result.entities) == 1
        assert result.entities[0].name == "Valid Person"


class TestParseExtractionResponse:
    def test_parse_valid_tool_use_response(self) -> None:
        service = EntityExtractionService(graph_service=AsyncMock(), anthropic_client=AsyncMock())

        entities = [
            {"name": "Person A", "entity_type": "person", "description": "A person", "confidence": 0.9},
            {"name": "Project B", "entity_type": "project"},
        ]
        relationships = [
            {"source_entity": "Person A", "target_entity": "Project B", "relationship_type": "owns", "confidence": 0.8},
        ]
        message = _make_message_response(entities, relationships)
        log = MagicMock()

        parsed_entities, parsed_rels = service._parse_extraction_response(message, log)

        assert len(parsed_entities) == 2
        assert parsed_entities[0].name == "Person A"
        assert parsed_entities[0].entity_type == EntityType.person
        assert parsed_entities[0].confidence == 0.9
        assert parsed_entities[1].entity_type == EntityType.project
        assert len(parsed_rels) == 1
        assert parsed_rels[0].relationship_type == "owns"

    def test_parse_empty_response(self) -> None:
        service = EntityExtractionService(graph_service=AsyncMock(), anthropic_client=AsyncMock())
        message = _make_message_response([], [])
        log = MagicMock()

        entities, rels = service._parse_extraction_response(message, log)

        assert entities == []
        assert rels == []

    def test_parse_filters_invalid_entity_type(self) -> None:
        service = EntityExtractionService(graph_service=AsyncMock(), anthropic_client=AsyncMock())
        entities = [
            {"name": "Valid", "entity_type": "person"},
            {"name": "Invalid", "entity_type": "unknown_type"},
        ]
        message = _make_message_response(entities, [])
        log = MagicMock()

        parsed_entities, _ = service._parse_extraction_response(message, log)

        assert len(parsed_entities) == 1
        assert parsed_entities[0].name == "Valid"

    def test_parse_handles_no_tool_use_block(self) -> None:
        service = EntityExtractionService(graph_service=AsyncMock(), anthropic_client=AsyncMock())
        message = SimpleNamespace(
            content=[SimpleNamespace(type="text", text="No tool use")],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )
        log = MagicMock()

        entities, rels = service._parse_extraction_response(message, log)

        assert entities == []
        assert rels == []

    def test_all_entity_types_valid(self) -> None:
        """Verify all EntityType values are in VALID_ENTITY_TYPES."""
        for entity_type in EntityType:
            assert entity_type.value in VALID_ENTITY_TYPES
