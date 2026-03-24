"""Base connector interface for external integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class IngestionRecord:
    """A record of content fetched from an external source for ingestion."""

    content: str
    metadata: dict = field(default_factory=dict)


@dataclass
class SourceInfo:
    """Describes an available source (e.g., a Slack channel, Drive folder)."""

    id: str
    name: str
    extra: dict = field(default_factory=dict)


class BaseConnector(ABC):
    """Abstract base class for integration connectors."""

    @abstractmethod
    async def fetch_content(
        self, integration: object, since_cursor: str | None = None
    ) -> list[IngestionRecord]:
        """Fetch new content from the external source since the given cursor.

        Args:
            integration: The Integration model instance.
            since_cursor: Opaque cursor (e.g., timestamp) for incremental sync.

        Returns:
            List of ingestion records ready for storage.
        """

    @abstractmethod
    async def list_available_sources(self, integration: object) -> list[SourceInfo]:
        """List available sources (channels, folders, etc.) for the integration."""
