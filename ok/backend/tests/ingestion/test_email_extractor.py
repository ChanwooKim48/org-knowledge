"""Tests for the email text extractor."""

from __future__ import annotations

import pytest
from src.ingestion.extractors.email import EmailExtractor, html_to_text, normalize


@pytest.fixture
def extractor():
    return EmailExtractor()


class TestHtmlToText:
    def test_converts_html_to_readable_text(self):
        html = "<html><body><p>Hello <b>world</b></p></body></html>"
        result = html_to_text(html)
        assert "Hello" in result
        assert "world" in result

    def test_preserves_links(self):
        html = '<p>Visit <a href="https://example.com">our site</a></p>'
        result = html_to_text(html)
        assert "https://example.com" in result

    def test_strips_images(self):
        html = '<p>Text <img src="image.png" alt="photo"> more</p>'
        result = html_to_text(html)
        assert "image.png" not in result

    def test_handles_empty_html(self):
        result = html_to_text("")
        assert result.strip() == ""

    def test_handles_complex_email_html(self):
        html = """
        <html>
        <head><style>p { color: red; }</style></head>
        <body>
            <div class="email-content">
                <p>Dear Team,</p>
                <p>Please review the <a href="https://docs.example.com/report">Q1 report</a>.</p>
                <ul>
                    <li>Revenue up 15%</li>
                    <li>Costs down 5%</li>
                </ul>
                <p>Best regards,<br>Manager</p>
            </div>
        </body>
        </html>
        """
        result = html_to_text(html)
        assert "Dear Team" in result
        assert "Q1 report" in result
        assert "Revenue up 15%" in result


class TestNormalize:
    def test_collapses_multiple_blank_lines(self):
        text = "Line 1\n\n\n\n\nLine 2"
        result = normalize(text)
        assert result == "Line 1\n\nLine 2"

    def test_collapses_spaces(self):
        text = "Hello    world"
        result = normalize(text)
        assert result == "Hello world"

    def test_strips_whitespace(self):
        text = "  \n  Hello  \n  "
        result = normalize(text)
        assert result.startswith("Hello")

    def test_empty_string(self):
        assert normalize("") == ""

    def test_preserves_single_newlines(self):
        text = "Line 1\nLine 2"
        result = normalize(text)
        assert "Line 1\nLine 2" in result


class TestEmailExtractor:
    async def test_extract_bytes_as_plain_text(self, extractor):
        result = await extractor.extract(b"Hello world from email")
        assert result == "Hello world from email"

    def test_extract_email_plain_text(self, extractor):
        result = extractor.extract_email("Hello plain text", "text/plain")
        assert result == "Hello plain text"

    def test_extract_email_html(self, extractor):
        result = extractor.extract_email("<p>Hello HTML</p>", "text/html")
        assert "Hello HTML" in result

    def test_extract_email_microsoft_html_type(self, extractor):
        """Microsoft Graph returns body_content_type as 'html' not 'text/html'."""
        result = extractor.extract_email("<p>Microsoft HTML</p>", "html")
        assert "Microsoft HTML" in result

    def test_extract_email_normalizes_output(self, extractor):
        result = extractor.extract_email("Hello    world\n\n\n\nEnd", "text/plain")
        assert result == "Hello world\n\nEnd"
