"""Tests for vector embedding service."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from src.graph.embeddings import EMBEDDING_MODEL, MAX_BATCH_SIZE, EmbeddingService


def _make_embedding_response(embeddings: list[list[float]]) -> SimpleNamespace:
    """Create a mock OpenAI embeddings response."""
    return SimpleNamespace(data=[SimpleNamespace(embedding=emb) for emb in embeddings])


class TestEmbeddingService:
    @pytest.fixture
    def mock_openai(self) -> AsyncMock:
        return AsyncMock()

    @pytest.fixture
    def service(self, mock_openai: AsyncMock) -> EmbeddingService:
        with patch("src.graph.embeddings.AsyncOpenAI", return_value=mock_openai):
            svc = EmbeddingService()
        return svc

    async def test_generate_single_embedding(self, service: EmbeddingService, mock_openai: AsyncMock) -> None:
        mock_embedding = [0.1] * 1536
        mock_openai.embeddings.create = AsyncMock(return_value=_make_embedding_response([mock_embedding]))

        result = await service.generate_embedding("Park Sunwoo — VP of Claims")

        assert result == mock_embedding
        mock_openai.embeddings.create.assert_called_once_with(
            model=EMBEDDING_MODEL,
            input="Park Sunwoo — VP of Claims",
        )

    async def test_generate_batch_embeddings(self, service: EmbeddingService, mock_openai: AsyncMock) -> None:
        mock_embeddings = [[0.1 * i] * 1536 for i in range(3)]
        mock_openai.embeddings.create = AsyncMock(return_value=_make_embedding_response(mock_embeddings))

        texts = ["entity1", "entity2", "entity3"]
        result = await service.generate_embeddings_batch(texts)

        assert len(result) == 3
        mock_openai.embeddings.create.assert_called_once_with(
            model=EMBEDDING_MODEL,
            input=texts,
        )

    async def test_generate_batch_empty_list(self, service: EmbeddingService, mock_openai: AsyncMock) -> None:
        result = await service.generate_embeddings_batch([])
        assert result == []
        mock_openai.embeddings.create.assert_not_called()

    async def test_generate_batch_handles_large_batch(self, service: EmbeddingService, mock_openai: AsyncMock) -> None:
        """Test batch splitting when input exceeds MAX_BATCH_SIZE."""
        batch_size = MAX_BATCH_SIZE + 10
        texts = [f"entity_{i}" for i in range(batch_size)]

        # First call returns MAX_BATCH_SIZE embeddings, second call returns 10
        batch1_embeddings = [[0.1] * 1536 for _ in range(MAX_BATCH_SIZE)]
        batch2_embeddings = [[0.2] * 1536 for _ in range(10)]

        mock_openai.embeddings.create = AsyncMock(
            side_effect=[
                _make_embedding_response(batch1_embeddings),
                _make_embedding_response(batch2_embeddings),
            ]
        )

        result = await service.generate_embeddings_batch(texts)

        assert len(result) == batch_size
        assert mock_openai.embeddings.create.call_count == 2


class TestBuildEmbeddingInput:
    def test_with_description(self) -> None:
        result = EmbeddingService.build_embedding_input("Park Sunwoo", "VP of Claims Operations")
        assert result == "Park Sunwoo — VP of Claims Operations"

    def test_without_description(self) -> None:
        result = EmbeddingService.build_embedding_input("Park Sunwoo", None)
        assert result == "Park Sunwoo"

    def test_with_empty_description(self) -> None:
        result = EmbeddingService.build_embedding_input("Park Sunwoo", "")
        assert result == "Park Sunwoo"
