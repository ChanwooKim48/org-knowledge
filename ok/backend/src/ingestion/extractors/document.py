"""Document text extractors for .txt, .pdf, and .docx files."""

from __future__ import annotations

import asyncio
import io

from src.ingestion.exceptions import ExtractionError
from src.ingestion.extractors.base import BaseExtractor


class TxtExtractor(BaseExtractor):
    """Extract text from plain text files."""

    async def extract(self, file_bytes: bytes) -> str:
        try:
            return file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                return file_bytes.decode("latin-1")
            except Exception as e:
                raise ExtractionError(f"Failed to decode text file: {e}") from e


class PdfExtractor(BaseExtractor):
    """Extract text from PDF files using pypdf."""

    extraction_method: str = "pypdf"

    async def extract(self, file_bytes: bytes) -> str:
        try:
            return await asyncio.to_thread(self._extract_sync, file_bytes)
        except ExtractionError:
            raise
        except Exception as e:
            raise ExtractionError(f"Failed to extract text from PDF: {e}") from e

    def _extract_sync(self, file_bytes: bytes) -> str:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                # Strip null bytes — pypdf can produce \x00 from certain fonts/encodings
                text = text.replace("\x00", "")
                pages.append(text)
        return "\n".join(pages)


class DocxExtractor(BaseExtractor):
    """Extract text from Word documents using python-docx.

    Extracts both paragraph text and table cell text.
    """

    extraction_method: str = "python-docx"

    async def extract(self, file_bytes: bytes) -> str:
        try:
            return await asyncio.to_thread(self._extract_sync, file_bytes)
        except ExtractionError:
            raise
        except Exception as e:
            raise ExtractionError(f"Failed to extract text from DOCX: {e}") from e

    def _extract_sync(self, file_bytes: bytes) -> str:
        from docx import Document

        doc = Document(io.BytesIO(file_bytes))

        parts: list[str] = []

        # Extract paragraph text
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                parts.append(paragraph.text)

        # Extract table text
        for table in doc.tables:
            for row in table.rows:
                row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_text:
                    parts.append(" | ".join(row_text))

        return "\n".join(parts)
