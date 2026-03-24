"""Gmail connector — fetches emails via Gmail API v1 REST endpoints."""

from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog

from src.integrations.connectors.base import BaseConnector, IngestionRecord, SourceInfo
from src.integrations.encryption import decrypt_token

logger = structlog.get_logger()

GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"

# Gmail API rate limit: 250 quota units/user/sec (list=5, get=5)
MESSAGE_GET_DELAY_SECONDS = 0.05

# Skip emails larger than 5 MB
MAX_EMAIL_SIZE_BYTES = 5 * 1024 * 1024


class EmailGoogleConnector(BaseConnector):
    """Connector for fetching emails via Gmail API v1."""

    async def fetch_content(
        self, integration: object, since_cursor: str | None = None
    ) -> list[IngestionRecord]:
        """Fetch emails since the last sync cursor.

        Args:
            integration: The Integration model instance.
            since_cursor: Epoch timestamp string for incremental sync.

        Returns:
            List of IngestionRecords, one per email.
        """
        config = integration.config or {}  # type: ignore[attr-defined]
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            logger.warning("email_google_no_token", integration_id=integration.id)  # type: ignore[attr-defined]
            return []

        access_token = decrypt_token(encrypted_token)
        cursor = config.get("last_sync_cursor") or since_cursor

        # List message IDs
        message_stubs = await self.list_messages(access_token, after_timestamp=cursor)
        if not message_stubs:
            return []

        records: list[IngestionRecord] = []
        latest_internal_date: str | None = None

        for stub in message_stubs:
            msg_id = stub["id"]

            # Fetch full message
            message = await self.get_message(access_token, msg_id)

            # Check size
            size_estimate = message.get("sizeEstimate", 0)
            if size_estimate > MAX_EMAIL_SIZE_BYTES:
                logger.warning(
                    "email_google_skipping_large_email",
                    message_id=msg_id,
                    size=size_estimate,
                )
                continue

            # Extract body
            payload = message.get("payload", {})
            body_text, body_type = extract_body_from_payload(payload)
            if not body_text:
                continue

            # Extract headers
            headers = extract_headers(payload.get("headers", []))

            # Track latest internalDate for cursor update
            internal_date = message.get("internalDate", "")
            if internal_date and (latest_internal_date is None or internal_date > latest_internal_date):
                latest_internal_date = internal_date

            metadata: dict[str, Any] = {
                "source_integration_id": integration.id,  # type: ignore[attr-defined]
                "message_id": msg_id,
                "thread_id": message.get("threadId", ""),
                "subject": headers.get("subject", ""),
                "from_email": headers.get("from", ""),
                "to": headers.get("to", ""),
                "date": headers.get("date", ""),
                "body_type": body_type,
                "size_estimate": size_estimate,
                "sync_timestamp": datetime.now(UTC).isoformat(),
            }

            records.append(IngestionRecord(content=body_text, metadata=metadata))

            # Rate limiting delay between message fetches
            await asyncio.sleep(MESSAGE_GET_DELAY_SECONDS)

        # Update sync cursor in config
        if latest_internal_date:
            # Convert milliseconds to seconds for Gmail `after:` query
            cursor_seconds = str(int(latest_internal_date) // 1000)
            config["last_sync_cursor"] = cursor_seconds
            config["last_sync_timestamp"] = datetime.now(UTC).isoformat()

        return records

    async def list_available_sources(self, integration: object) -> list[SourceInfo]:
        """Gmail doesn't have selectable sources — returns empty list."""
        return []

    async def list_messages(
        self, access_token: str, after_timestamp: str | None = None
    ) -> list[dict]:
        """List message IDs from Gmail API, optionally filtered by date.

        Args:
            access_token: OAuth access token.
            after_timestamp: Epoch seconds string for `after:` query filter.

        Returns:
            List of dicts with `id` and `threadId`.
        """
        async with httpx.AsyncClient(timeout=15.0) as client:
            messages: list[dict] = []
            page_token = None
            params: dict[str, str | int] = {"maxResults": 100}
            if after_timestamp:
                params["q"] = f"after:{after_timestamp}"
            while True:
                if page_token:
                    params["pageToken"] = page_token
                resp = await client.get(
                    f"{GMAIL_API_BASE}/messages",
                    params=params,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                data = resp.json()
                messages.extend(data.get("messages", []))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
            return messages

    async def get_message(self, access_token: str, message_id: str) -> dict:
        """Fetch a full Gmail message by ID.

        Args:
            access_token: OAuth access token.
            message_id: Gmail message ID.

        Returns:
            Full message payload dict.
        """
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{GMAIL_API_BASE}/messages/{message_id}",
                params={"format": "full"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()


def extract_body_from_payload(payload: dict) -> tuple[str, str]:
    """Recursively extract body text from Gmail message payload.

    Prefers text/plain over text/html.

    Returns:
        Tuple of (decoded_text, mime_type).
    """
    mime_type = payload.get("mimeType", "")

    # Single-part message — body is directly on payload
    if not payload.get("parts"):
        body_data = payload.get("body", {}).get("data", "")
        if body_data:
            decoded = _decode_base64url(body_data)
            return decoded, mime_type
        return "", mime_type

    # Multipart — recurse into parts
    text_plain: str | None = None
    text_html: str | None = None

    for part in payload.get("parts", []):
        part_mime = part.get("mimeType", "")
        if part_mime.startswith("multipart/"):
            result, result_mime = extract_body_from_payload(part)
            if result:
                if result_mime == "text/plain":
                    text_plain = result
                elif result_mime == "text/html":
                    text_html = result
        elif part_mime == "text/plain":
            body_data = part.get("body", {}).get("data", "")
            if body_data:
                text_plain = _decode_base64url(body_data)
        elif part_mime == "text/html":
            body_data = part.get("body", {}).get("data", "")
            if body_data:
                text_html = _decode_base64url(body_data)

    if text_plain:
        return text_plain, "text/plain"
    if text_html:
        return text_html, "text/html"
    return "", ""


def extract_headers(headers: list[dict]) -> dict[str, str]:
    """Extract key headers from Gmail message headers list."""
    header_map = {h["name"].lower(): h["value"] for h in headers}
    return {
        "subject": header_map.get("subject", ""),
        "from": header_map.get("from", ""),
        "to": header_map.get("to", ""),
        "date": header_map.get("date", ""),
        "message_id": header_map.get("message-id", ""),
    }


def _decode_base64url(data: str) -> str:
    """Decode base64url-encoded data (Gmail body encoding)."""
    # Add padding if needed
    padded = data + "=" * (4 - len(data) % 4)
    decoded_bytes = base64.urlsafe_b64decode(padded)
    return decoded_bytes.decode("utf-8", errors="replace")
