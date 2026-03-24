"""Tests for the Google Drive document extractor."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from src.ingestion.extractors.google_drive import GoogleDriveExtractor, _normalize_text


@pytest.fixture
def extractor():
    return GoogleDriveExtractor()


class TestNormalizeText:
    def test_collapses_multiple_blank_lines(self):
        """Multiple blank lines are collapsed to a single blank line."""
        text = "Hello\n\n\n\n\nWorld"
        result = _normalize_text(text)
        assert result == "Hello\n\nWorld"

    def test_collapses_spaces(self):
        """Multiple spaces are collapsed to a single space."""
        text = "Hello    World"
        result = _normalize_text(text)
        assert result == "Hello World"

    def test_strips_whitespace(self):
        """Leading and trailing whitespace is stripped."""
        text = "  \n\n  Hello World  \n\n  "
        result = _normalize_text(text)
        assert result == "Hello World"

    def test_empty_string(self):
        """Empty string returns empty string."""
        assert _normalize_text("") == ""

    def test_preserves_single_newlines(self):
        """Single newlines between paragraphs are preserved."""
        text = "Line 1\nLine 2\nLine 3"
        result = _normalize_text(text)
        assert result == "Line 1\nLine 2\nLine 3"


class TestGoogleDriveExtractor:
    async def test_extracts_utf8_text(self, extractor):
        """extract handles UTF-8 encoded text."""
        content = "Hello, 한글 텍스트"
        result = await extractor.extract(content.encode("utf-8"))
        assert "한글" in result

    async def test_falls_back_to_latin1(self, extractor):
        """extract falls back to latin-1 if UTF-8 fails."""
        content = b"\xe9\xe8\xea"  # Latin-1 characters
        result = await extractor.extract(content)
        assert len(result) > 0

    async def test_normalizes_whitespace(self, extractor):
        """extract normalizes excessive whitespace."""
        content = "Hello\n\n\n\n\nWorld    with   spaces"
        result = await extractor.extract(content.encode("utf-8"))
        assert "\n\n\n" not in result
        assert "    " not in result


class TestExtractByMimeType:
    async def test_pdf_delegates_to_pdf_extractor(self, extractor):
        """extract_by_mime_type delegates PDF files to PdfExtractor."""
        with patch("src.ingestion.extractors.google_drive.PdfExtractor") as mock_pdf:
            mock_instance = mock_pdf.return_value
            mock_instance.extract = AsyncMock(return_value="PDF text content")
            result = await extractor.extract_by_mime_type(b"pdf bytes", "application/pdf")

        assert "PDF text content" in result

    async def test_docx_delegates_to_docx_extractor(self, extractor):
        """extract_by_mime_type delegates DOCX files to DocxExtractor."""
        docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        with patch("src.ingestion.extractors.google_drive.DocxExtractor") as mock_docx:
            mock_instance = mock_docx.return_value
            mock_instance.extract = AsyncMock(return_value="DOCX text content")
            result = await extractor.extract_by_mime_type(b"docx bytes", docx_mime)

        assert "DOCX text content" in result

    async def test_txt_delegates_to_txt_extractor(self, extractor):
        """extract_by_mime_type delegates TXT files to TxtExtractor."""
        with patch("src.ingestion.extractors.google_drive.TxtExtractor") as mock_txt:
            mock_instance = mock_txt.return_value
            mock_instance.extract = AsyncMock(return_value="Plain text content")
            result = await extractor.extract_by_mime_type(b"text bytes", "text/plain")

        assert "Plain text content" in result

    async def test_unknown_mime_type_treats_as_text(self, extractor):
        """extract_by_mime_type treats unknown MIME types as plain text."""
        result = await extractor.extract_by_mime_type(b"some content", "application/unknown")
        assert "some content" in result
