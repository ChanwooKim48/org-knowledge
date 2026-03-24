"""Slack connector — fetches messages from configured channels."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import structlog
from slack_sdk.web.async_client import AsyncWebClient

from src.integrations.connectors.base import BaseConnector, IngestionRecord, SourceInfo
from src.integrations.encryption import decrypt_token

logger = structlog.get_logger()

# Slack rate limit: Tier 3 ~50 req/min for conversations.history
# Small delay between channel fetches to stay well within limits
CHANNEL_FETCH_DELAY_SECONDS = 0.5


class SlackConnector(BaseConnector):
    """Connector for fetching messages from Slack channels."""

    async def fetch_content(
        self, integration: object, since_cursor: str | None = None
    ) -> list[IngestionRecord]:
        """Fetch messages from all selected channels since last sync.

        Returns a list of IngestionRecords, one per channel batch.
        """
        config = integration.config or {}  # type: ignore[attr-defined]
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            logger.warning("slack_no_token", integration_id=integration.id)  # type: ignore[attr-defined]
            return []

        bot_token = decrypt_token(encrypted_token)
        channels = config.get("channels", [])
        selected_channels = [ch for ch in channels if ch.get("selected")]

        records: list[IngestionRecord] = []

        for channel_info in selected_channels:
            channel_id = channel_info["id"]
            oldest = channel_info.get("last_sync_ts") or since_cursor or "0"

            messages = await self.fetch_messages(bot_token, channel_id, oldest)

            if messages:
                # Combine messages into a single content block per channel
                content_parts = []
                for msg in messages:
                    author = msg.get("user", "unknown")
                    text = msg.get("text", "")
                    ts = msg.get("ts", "")
                    content_parts.append(f"[{author}] ({ts}): {text}")

                content = "\n".join(content_parts)

                # Find the latest timestamp for sync cursor update
                latest_ts = max(msg.get("ts", "0") for msg in messages)

                records.append(IngestionRecord(
                    content=content,
                    metadata={
                        "source_integration_id": integration.id,  # type: ignore[attr-defined]
                        "channel_id": channel_id,
                        "channel_name": channel_info.get("name", ""),
                        "message_ts": latest_ts,
                        "thread_ts": None,
                        "author_slack_id": None,
                        "author_name": None,
                        "message_count": len(messages),
                        "sync_timestamp": datetime.now(UTC).isoformat(),
                    },
                ))

                # Update sync cursor in channel config
                channel_info["last_sync_ts"] = latest_ts

            # Rate limit delay between channels
            if len(selected_channels) > 1:
                await asyncio.sleep(CHANNEL_FETCH_DELAY_SECONDS)

        return records

    async def list_available_sources(self, integration: object) -> list[SourceInfo]:
        """List available Slack channels for the integration."""
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            return []

        bot_token = decrypt_token(encrypted_token)
        channels = await self.fetch_channels(bot_token)
        return [
            SourceInfo(
                id=ch["id"],
                name=ch.get("name", ""),
                extra={"num_members": ch.get("num_members", 0)},
            )
            for ch in channels
        ]

    async def fetch_channels(self, bot_token: str) -> list[dict[str, Any]]:
        """Fetch available public channels from Slack workspace."""
        client = AsyncWebClient(token=bot_token)
        channels: list[dict[str, Any]] = []
        cursor = None

        while True:
            result = await client.conversations_list(
                types="public_channel", limit=200, cursor=cursor
            )
            channels.extend(result.get("channels", []))  # type: ignore[union-attr]

            response_metadata = result.get("response_metadata", {})  # type: ignore[union-attr]
            next_cursor = response_metadata.get("next_cursor", "")
            if not next_cursor:
                break
            cursor = next_cursor

        return channels

    async def fetch_messages(
        self, bot_token: str, channel_id: str, oldest: str
    ) -> list[dict[str, Any]]:
        """Fetch messages from a channel since the given timestamp, with pagination."""
        client = AsyncWebClient(token=bot_token)
        messages: list[dict[str, Any]] = []
        cursor = None

        while True:
            result = await client.conversations_history(
                channel=channel_id, oldest=oldest, limit=100, cursor=cursor
            )
            messages.extend(result.get("messages", []))  # type: ignore[union-attr]

            if not result.get("has_more"):  # type: ignore[union-attr]
                break

            response_metadata = result.get("response_metadata", {})  # type: ignore[union-attr]
            next_cursor = response_metadata.get("next_cursor", "")
            if not next_cursor:
                break
            cursor = next_cursor

        return messages
