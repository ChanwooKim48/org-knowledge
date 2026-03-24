"""Google Drive document text extractor.

Normalizes text from Google Docs exports and delegates binary file extraction
to the existing DocumentExtractor classes.
"""

from __future__ import annotations

import re

from src.ingestion.extractors.base import BaseExtractor
from src.ingestion.extractors.document import DocxExtractor, PdfExtractor, TxtExtractor


class GoogleDriveExtractor(BaseExtractor):
    """Extract and normalize text from Google Drive documents.

    - Google Docs content (already plain text from API export): normalize whitespace
    - Binary files (.docx, .pdf, .txt): delegate to existing extractors
    """

    async def extract(self, file_bytes: bytes) -> str:
        """Extract text from file bytes, normalizing whitespace."""
        try:
            text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = file_bytes.decode("latin-1", errors="replace")
        return _normalize_text(text)

    async def extract_by_mime_type(self, file_bytes: bytes, mime_type: str) -> str:
        """Extract text using the appropriate extractor for the MIME type."""
        if mime_type == "application/pdf":
            extractor = PdfExtractor()
            text = await extractor.extract(file_bytes)
        elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            extractor = DocxExtractor()
            text = await extractor.extract(file_bytes)
        elif mime_type == "text/plain":
            extractor = TxtExtractor()
            text = await extractor.extract(file_bytes)
        else:
            # Default: treat as plain text (e.g., Google Docs export)
            text = await self.extract(file_bytes)
        return _normalize_text(text)


def _normalize_text(text: str) -> str:
    """Normalize whitespace in extracted text.

    - Collapse multiple blank lines to a single blank line
    - Strip leading/trailing whitespace
    - Normalize unicode whitespace
    """
    # Replace multiple consecutive newlines with double newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Collapse runs of spaces/tabs within lines
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()
