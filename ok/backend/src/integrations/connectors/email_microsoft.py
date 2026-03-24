"""Microsoft Graph email connector — fetches emails via Microsoft Graph API v1.0."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog

from src.integrations.connectors.base import BaseConnector, IngestionRecord, SourceInfo
from src.integrations.encryption import decrypt_token

logger = structlog.get_logger()

GRAPH_API_BASE = "https://graph.microsoft.com/v1.0/me/messages"

# Microsoft Graph: 10,000 requests per 10 minutes per mailbox
PAGINATION_DELAY_SECONDS = 0.05

# Skip emails with body larger than 5 MB
MAX_BODY_SIZE_BYTES = 5 * 1024 * 1024

# Fields to select from Microsoft Graph
SELECT_FIELDS = "id,subject,from,toRecipients,receivedDateTime,body,bodyPreview,conversationId"


class EmailMicrosoftConnector(BaseConnector):
    """Connector for fetching emails via Microsoft Graph API v1.0."""

    async def fetch_content(
        self, integration: object, since_cursor: str | None = None
    ) -> list[IngestionRecord]:
        """Fetch emails since the last sync cursor.

        Args:
            integration: The Integration model instance.
            since_cursor: ISO 8601 datetime string for incremental sync.

        Returns:
            List of IngestionRecords, one per email.
        """
        config = integration.config or {}  # type: ignore[attr-defined]
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            logger.warning("email_microsoft_no_token", integration_id=integration.id)  # type: ignore[attr-defined]
            return []

        access_token = decrypt_token(encrypted_token)
        cursor = config.get("last_sync_cursor") or since_cursor

        messages = await self.list_messages(access_token, since_datetime=cursor)
        if not messages:
            return []

        records: list[IngestionRecord] = []
        latest_received: str | None = None

        for msg in messages:
            # Check body size
            body = msg.get("body", {})
            body_content = body.get("content", "")
            if len(body_content.encode("utf-8")) > MAX_BODY_SIZE_BYTES:
                logger.warning(
                    "email_microsoft_skipping_large_email",
                    message_id=msg.get("id"),
                    body_size=len(body_content.encode("utf-8")),
                )
                continue

            if not body_content:
                continue

            # Track latest receivedDateTime for cursor
            received_dt = msg.get("receivedDateTime", "")
            if received_dt and (latest_received is None or received_dt > latest_received):
                latest_received = received_dt

            from_info = msg.get("from", {}).get("emailAddress", {})
            to_recipients = [
                r.get("emailAddress", {}).get("address", "")
                for r in msg.get("toRecipients", [])
            ]

            metadata: dict[str, Any] = {
                "source_integration_id": integration.id,  # type: ignore[attr-defined]
                "message_id": msg.get("id", ""),
                "conversation_id": msg.get("conversationId", ""),
                "subject": msg.get("subject", ""),
                "from_email": from_info.get("address", ""),
                "from_name": from_info.get("name", ""),
                "to_recipients": to_recipients,
                "received_datetime": received_dt,
                "body_content_type": body.get("contentType", "html"),
                "sync_timestamp": datetime.now(UTC).isoformat(),
            }

            records.append(IngestionRecord(content=body_content, metadata=metadata))

        # Update sync cursor in config
        if latest_received:
            config["last_sync_cursor"] = latest_received
            config["last_sync_timestamp"] = datetime.now(UTC).isoformat()

        return records

    async def list_available_sources(self, integration: object) -> list[SourceInfo]:
        """Microsoft email doesn't have selectable sources — returns empty list."""
        return []

    async def list_messages(
        self, access_token: str, since_datetime: str | None = None
    ) -> list[dict]:
        """List messages from Microsoft Graph API with optional date filter.

        Args:
            access_token: OAuth access token.
            since_datetime: ISO 8601 datetime string for $filter.

        Returns:
            List of message dicts with body included.
        """
        async with httpx.AsyncClient(timeout=15.0) as client:
            messages: list[dict] = []
            params: dict[str, str] = {
                "$select": SELECT_FIELDS,
                "$top": "50",
                "$orderby": "receivedDateTime asc",
            }
            if since_datetime:
                params["$filter"] = f"receivedDateTime ge {since_datetime}"

            url: str | None = GRAPH_API_BASE
            is_first_page = True

            while url:
                resp = await client.get(
                    url,
                    params=params if is_first_page else None,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                data = resp.json()
                messages.extend(data.get("value", []))
                url = data.get("@odata.nextLink")
                is_first_page = False

                if url:
                    await asyncio.sleep(PAGINATION_DELAY_SECONDS)

            return messages
