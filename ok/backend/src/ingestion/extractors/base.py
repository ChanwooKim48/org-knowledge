"""Base extractor interface for document text extraction."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseExtractor(ABC):
    """Abstract base class for document text extractors."""

    @abstractmethod
    async def extract(self, file_bytes: bytes) -> str:
        """Extract text content from file bytes.

        Args:
            file_bytes: Raw file content as bytes.

        Returns:
            Extracted text content as a string.

        Raises:
            ExtractionError: If text extraction fails.
        """
