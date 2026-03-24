"""Slack message extractor — formats Slack messages for entity extraction."""

from __future__ import annotations

from src.ingestion.extractors.base import BaseExtractor


class SlackExtractor(BaseExtractor):
    """Format Slack messages into extractable text content.

    Takes raw Slack message text (already fetched by the connector)
    and normalizes it for the entity extraction pipeline.
    """

    async def extract(self, file_bytes: bytes) -> str:
        """Extract and normalize text from Slack message content.

        The input is pre-formatted message text from the SlackConnector,
        not raw Slack API JSON. This extractor handles encoding and
        basic cleanup.
        """
        try:
            text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = file_bytes.decode("latin-1")

        # Strip empty lines and normalize whitespace
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines)
