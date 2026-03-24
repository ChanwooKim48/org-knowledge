"""Email text extractor — converts HTML email bodies to plain text.

Shared by both Google (Gmail) and Microsoft (Graph) email connectors.
The connector extracts the raw body; this extractor normalizes it.
"""

from __future__ import annotations

import re

import html2text

from src.ingestion.extractors.base import BaseExtractor


class EmailExtractor(BaseExtractor):
    """Extract and normalize text from email bodies.

    - text/plain content: normalize whitespace
    - text/html content: convert to plain text via html2text, then normalize
    """

    async def extract(self, file_bytes: bytes) -> str:
        """Extract text from raw bytes (default: treat as plain text)."""
        try:
            text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = file_bytes.decode("latin-1", errors="replace")
        return normalize(text)

    def extract_email(self, raw_content: str, body_type: str) -> str:
        """Extract clean text from email content based on body type.

        Args:
            raw_content: The raw email body content.
            body_type: MIME type — "text/plain" or "text/html".

        Returns:
            Clean, normalized plain text.
        """
        if body_type == "text/html" or body_type == "html":
            text = html_to_text(raw_content)
        else:
            text = raw_content
        return normalize(text)


def html_to_text(html_content: str) -> str:
    """Convert HTML to readable plain text using html2text.

    Preserves links as markdown, strips images, keeps emphasis.
    """
    h = html2text.HTML2Text()
    h.ignore_images = True
    h.ignore_emphasis = False
    h.body_width = 0  # Don't wrap lines
    h.unicode_snob = True
    h.protect_links = True
    return h.handle(html_content)


def normalize(text: str) -> str:
    """Normalize whitespace in extracted text.

    - Collapse multiple blank lines to a single blank line
    - Collapse runs of spaces/tabs within lines
    - Strip leading/trailing whitespace
    """
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()
