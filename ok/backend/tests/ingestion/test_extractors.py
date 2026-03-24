"""Unit tests for document text extractors."""

from __future__ import annotations

from pathlib import Path

import pytest
from src.ingestion.exceptions import ExtractionError
from src.ingestion.extractors import get_extraction_method, get_extractor
from src.ingestion.extractors.document import DocxExtractor, PdfExtractor, TxtExtractor

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# --- TxtExtractor ---


class TestTxtExtractor:
    async def test_extract_utf8_text(self) -> None:
        extractor = TxtExtractor()
        content = b"Hello, world!\nSecond line."
        result = await extractor.extract(content)
        assert result == "Hello, world!\nSecond line."

    async def test_extract_empty_text(self) -> None:
        extractor = TxtExtractor()
        result = await extractor.extract(b"")
        assert result == ""

    async def test_extract_from_fixture(self) -> None:
        extractor = TxtExtractor()
        file_bytes = (FIXTURES_DIR / "sample.txt").read_bytes()
        result = await extractor.extract(file_bytes)
        assert "sample text file" in result
        assert "multiple lines" in result

    async def test_extract_latin1_fallback(self) -> None:
        """Non-UTF-8 bytes should fall back to latin-1 decoding."""
        extractor = TxtExtractor()
        # \xe9 is 'é' in latin-1 but invalid standalone UTF-8
        content = b"caf\xe9"
        result = await extractor.extract(content)
        assert result == "café"


# --- PdfExtractor ---


class TestPdfExtractor:
    async def test_extract_from_fixture(self) -> None:
        extractor = PdfExtractor()
        file_bytes = (FIXTURES_DIR / "sample.pdf").read_bytes()
        result = await extractor.extract(file_bytes)
        assert "Page one text" in result
        assert "Page two text" in result

    async def test_extract_empty_pdf_bytes(self) -> None:
        """Invalid/empty bytes should raise ExtractionError."""
        extractor = PdfExtractor()
        with pytest.raises(ExtractionError, match="Failed to extract text from PDF"):
            await extractor.extract(b"not a pdf")

    async def test_extraction_method_attribute(self) -> None:
        assert PdfExtractor.extraction_method == "pypdf"


# --- DocxExtractor ---


class TestDocxExtractor:
    async def test_extract_from_fixture(self) -> None:
        extractor = DocxExtractor()
        file_bytes = (FIXTURES_DIR / "sample.docx").read_bytes()
        result = await extractor.extract(file_bytes)
        assert "Document Title" in result
        assert "first paragraph" in result
        assert "second paragraph" in result

    async def test_extract_table_content(self) -> None:
        """Tables should be extracted as pipe-separated rows."""
        extractor = DocxExtractor()
        file_bytes = (FIXTURES_DIR / "sample.docx").read_bytes()
        result = await extractor.extract(file_bytes)
        assert "Header 1" in result
        assert "Value 1" in result

    async def test_extract_invalid_bytes(self) -> None:
        """Invalid bytes should raise ExtractionError."""
        extractor = DocxExtractor()
        with pytest.raises(ExtractionError, match="Failed to extract text from DOCX"):
            await extractor.extract(b"not a docx")

    async def test_extraction_method_attribute(self) -> None:
        assert DocxExtractor.extraction_method == "python-docx"


# --- Extractor Registry ---


class TestExtractorRegistry:
    def test_get_txt_extractor(self) -> None:
        extractor = get_extractor(".txt")
        assert isinstance(extractor, TxtExtractor)

    def test_get_pdf_extractor(self) -> None:
        extractor = get_extractor(".pdf")
        assert isinstance(extractor, PdfExtractor)

    def test_get_docx_extractor(self) -> None:
        extractor = get_extractor(".docx")
        assert isinstance(extractor, DocxExtractor)

    def test_get_unknown_extractor_raises(self) -> None:
        with pytest.raises(KeyError):
            get_extractor(".xlsx")

    def test_get_extraction_method(self) -> None:
        assert get_extraction_method(".txt") == "plaintext"
        assert get_extraction_method(".pdf") == "pypdf"
        assert get_extraction_method(".docx") == "python-docx"
        assert get_extraction_method(".unknown") == "unknown"
