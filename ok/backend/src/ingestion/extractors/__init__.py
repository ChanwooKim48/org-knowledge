"""Extractor registry mapping file extensions to extractors."""

from __future__ import annotations

from src.ingestion.extractors.base import BaseExtractor
from src.ingestion.extractors.document import DocxExtractor, PdfExtractor, TxtExtractor

# Registry mapping file extensions to extractor instances
EXTRACTOR_REGISTRY: dict[str, BaseExtractor] = {
    ".txt": TxtExtractor(),
    ".pdf": PdfExtractor(),
    ".docx": DocxExtractor(),
}

# Map of extensions to the extraction method name for metadata
EXTRACTION_METHODS: dict[str, str] = {
    ".txt": "plaintext",
    ".pdf": "pypdf",
    ".docx": "python-docx",
}


def get_extractor(extension: str) -> BaseExtractor:
    """Get the appropriate extractor for a file extension.

    Args:
        extension: File extension including the dot (e.g., ".pdf").

    Returns:
        The extractor instance for the given extension.

    Raises:
        KeyError: If no extractor is registered for the extension.
    """
    return EXTRACTOR_REGISTRY[extension.lower()]


def get_extraction_method(extension: str) -> str:
    """Get the extraction method name for metadata."""
    return EXTRACTION_METHODS.get(extension.lower(), "unknown")
