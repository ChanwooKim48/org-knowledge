"""Vector embedding generation via OpenAI text-embedding-3-small."""

from __future__ import annotations

import structlog
from openai import AsyncOpenAI

logger = structlog.get_logger()

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
MAX_BATCH_SIZE = 2048


class EmbeddingService:
    """Generate vector embeddings for entity storage."""

    def __init__(self) -> None:
        from src.core.config import settings

        api_key = settings.openai_api_key
        if not api_key:
            raise RuntimeError("OpenAI API key is not configured (OPENAI_API_KEY)")
        self._client = AsyncOpenAI(api_key=api_key)

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate a single embedding vector from text.

        Args:
            text: The text to embed (e.g., "entity name — description").

        Returns:
            A list of floats with EMBEDDING_DIMENSIONS dimensions.
        """
        try:
            response = await self._client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=text,
            )
            return response.data[0].embedding
        except Exception as exc:
            logger.error("embedding_generation_failed", error_type=type(exc).__name__, error=str(exc))
            raise RuntimeError(f"Embedding generation failed (OpenAI): {type(exc).__name__}: {exc}") from exc

    async def generate_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts in a single API call.

        Args:
            texts: List of texts to embed (max 2048 per batch).

        Returns:
            List of embedding vectors in the same order as input texts.
        """
        if not texts:
            return []

        all_embeddings: list[list[float]] = []
        for i in range(0, len(texts), MAX_BATCH_SIZE):
            batch = texts[i : i + MAX_BATCH_SIZE]
            try:
                response = await self._client.embeddings.create(
                    model=EMBEDDING_MODEL,
                    input=batch,
                )
            except Exception as exc:
                logger.error("batch_embedding_failed", error_type=type(exc).__name__, error=str(exc), batch_start=i)
                raise RuntimeError(f"Batch embedding failed (OpenAI): {type(exc).__name__}: {exc}") from exc
            # Response data is in the same order as input
            all_embeddings.extend(item.embedding for item in response.data)

        return all_embeddings

    @staticmethod
    def build_embedding_input(name: str, description: str | None) -> str:
        """Build the text input for embedding from entity name and description."""
        if description:
            return f"{name} — {description}"
        return name
