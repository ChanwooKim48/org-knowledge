"""Confluence connector — fetches pages from configured spaces."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import html2text
import httpx
import structlog

from src.integrations.connectors.base import BaseConnector, IngestionRecord, SourceInfo
from src.integrations.encryption import decrypt_token

logger = structlog.get_logger()

CONFLUENCE_API_V2_BASE = "https://api.atlassian.com/ex/confluence/{cloud_id}/wiki/api/v2"

# Rate limit: ~100 requests per 10 seconds per app per cloud instance
PAGE_FETCH_DELAY_SECONDS = 0.2

# Skip pages larger than 5 MB to prevent memory issues
MAX_PAGE_BODY_BYTES = 5 * 1024 * 1024


def storage_to_text(storage_html: str) -> str:
    """Convert Confluence storage format (XHTML-like) to plain text."""
    h = html2text.HTML2Text()
    h.ignore_links = False
    h.ignore_images = True
    h.body_width = 0  # No wrapping
    return h.handle(storage_html).strip()


class ConfluenceConnector(BaseConnector):
    """Connector for fetching pages from Confluence spaces."""

    async def fetch_content(
        self, integration: object, since_cursor: str | None = None
    ) -> list[IngestionRecord]:
        """Fetch pages from all selected spaces since last sync.

        Returns a list of IngestionRecords, one per page.
        """
        config = integration.config or {}  # type: ignore[attr-defined]
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            logger.warning("confluence_no_token", integration_id=integration.id)  # type: ignore[attr-defined]
            return []

        access_token = decrypt_token(encrypted_token)
        cloud_id = config.get("cloud_id", "")
        if not cloud_id:
            logger.warning("confluence_no_cloud_id", integration_id=integration.id)  # type: ignore[attr-defined]
            return []

        site_url = config.get("site_url", "")
        spaces = config.get("spaces", [])
        selected_spaces = [s for s in spaces if s.get("selected")]

        base_url = CONFLUENCE_API_V2_BASE.format(cloud_id=cloud_id)
        records: list[IngestionRecord] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}

            for space_info in selected_spaces:
                modified_after = space_info.get("last_sync_cursor") or since_cursor

                space_records = await self._fetch_space_pages(
                    client, headers, base_url, cloud_id, site_url,
                    space_info, modified_after, integration.id,  # type: ignore[attr-defined]
                )
                records.extend(space_records)

                # Update sync cursor to now for this space
                if space_records:
                    space_info["last_sync_cursor"] = datetime.now(UTC).isoformat()

        return records

    async def list_available_sources(self, integration: object) -> list[SourceInfo]:
        """List available Confluence spaces for the integration."""
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            return []

        config = integration.config or {}  # type: ignore[attr-defined]
        cloud_id = config.get("cloud_id", "")
        if not cloud_id:
            return []

        access_token = decrypt_token(encrypted_token)
        base_url = CONFLUENCE_API_V2_BASE.format(cloud_id=cloud_id)
        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}

        spaces = await self._paginate(
            httpx.AsyncClient(timeout=15.0),
            headers,
            f"{base_url}/spaces",
            {"limit": "250", "status": "current", "type": "global"},
            cloud_id,
        )
        return [
            SourceInfo(
                id=s["id"],
                name=s.get("name", ""),
                extra={"key": s.get("key", "")},
            )
            for s in spaces
        ]

    async def _fetch_space_pages(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        base_url: str,
        cloud_id: str,
        site_url: str,
        space_info: dict[str, Any],
        modified_after: str | None,
        integration_id: str,
    ) -> list[IngestionRecord]:
        """Fetch all pages in a space, including nested child pages."""
        space_id = space_info["id"]
        space_key = space_info.get("key", "")
        space_name = space_info.get("name", "")

        params: dict[str, str] = {
            "limit": "250",
            "body-format": "storage",
            "status": "current",
            "sort": "-modified-date",
        }

        pages = await self._paginate(
            client, headers,
            f"{base_url}/spaces/{space_id}/pages",
            params, cloud_id,
        )

        records: list[IngestionRecord] = []
        seen_page_ids: set[str] = set()

        for page in pages:
            page_records = await self._process_page_tree(
                client, headers, base_url, cloud_id, site_url,
                page, space_id, space_key, space_name,
                integration_id, None, seen_page_ids,
            )
            records.extend(page_records)

        return records

    async def _process_page_tree(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        base_url: str,
        cloud_id: str,
        site_url: str,
        page: dict[str, Any],
        space_id: str,
        space_key: str,
        space_name: str,
        integration_id: str,
        parent_id: str | None,
        seen_page_ids: set[str],
    ) -> list[IngestionRecord]:
        """Process a page and recursively fetch its children."""
        page_id = str(page.get("id", ""))
        if page_id in seen_page_ids:
            return []
        seen_page_ids.add(page_id)

        records: list[IngestionRecord] = []

        # Extract page body
        body = page.get("body", {})
        storage = body.get("storage", {})
        storage_value = storage.get("value", "")

        # Skip oversized pages
        if len(storage_value.encode("utf-8")) > MAX_PAGE_BODY_BYTES:
            logger.warning(
                "confluence_page_too_large",
                page_id=page_id,
                page_title=page.get("title"),
                size_bytes=len(storage_value.encode("utf-8")),
            )
        elif storage_value:
            plain_text = storage_to_text(storage_value)

            if plain_text:
                version = page.get("version", {})
                page_parent_id = page.get("parentId") or parent_id
                page_url = f"{site_url}/wiki/spaces/{space_key}/pages/{page_id}" if site_url else ""

                records.append(IngestionRecord(
                    content=plain_text,
                    metadata={
                        "source_integration_id": integration_id,
                        "page_id": page_id,
                        "page_title": page.get("title", ""),
                        "space_id": space_id,
                        "space_key": space_key,
                        "space_name": space_name,
                        "author_id": page.get("authorId", ""),
                        "page_url": page_url,
                        "parent_id": str(page_parent_id) if page_parent_id else None,
                        "last_modified": version.get("createdAt", ""),
                        "version_number": version.get("number", 1),
                        "sync_timestamp": datetime.now(UTC).isoformat(),
                    },
                ))

        await asyncio.sleep(PAGE_FETCH_DELAY_SECONDS)

        # Fetch child pages recursively
        children = await self._paginate(
            client, headers,
            f"{base_url}/pages/{page_id}/children",
            {"limit": "250"},
            cloud_id,
        )

        for child in children:
            # Child pages from /children endpoint may not include body — fetch individually
            if "body" not in child or not child.get("body"):
                child = await self._fetch_page_with_body(client, headers, base_url, child["id"])
                if not child:
                    continue

            child_records = await self._process_page_tree(
                client, headers, base_url, cloud_id, site_url,
                child, space_id, space_key, space_name,
                integration_id, page_id, seen_page_ids,
            )
            records.extend(child_records)

        return records

    async def _fetch_page_with_body(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        base_url: str,
        page_id: str,
    ) -> dict[str, Any] | None:
        """Fetch a single page with its body in storage format."""
        try:
            resp = await self._request_with_retry(
                client, headers,
                f"{base_url}/pages/{page_id}",
                {"body-format": "storage"},
            )
            return resp
        except httpx.HTTPStatusError:
            logger.warning("confluence_page_fetch_failed", page_id=page_id)
            return None

    async def _paginate(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        url: str,
        params: dict[str, str],
        cloud_id: str,
    ) -> list[dict[str, Any]]:
        """Cursor-based pagination using _links.next."""
        results: list[dict[str, Any]] = []

        while True:
            data = await self._request_with_retry(client, headers, url, params)
            results.extend(data.get("results", []))

            next_link = data.get("_links", {}).get("next")
            if not next_link:
                break
            # next_link is relative — prepend base URL
            url = f"https://api.atlassian.com/ex/confluence/{cloud_id}{next_link}"
            params = {}  # cursor already in URL

        return results

    async def _request_with_retry(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        url: str,
        params: dict[str, str],
    ) -> dict[str, Any]:
        """Make GET request with 429 rate limit handling."""
        resp = await client.get(url, params=params, headers=headers)

        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", "5"))
            logger.info("confluence_rate_limited", retry_after=retry_after)
            await asyncio.sleep(retry_after)
            resp = await client.get(url, params=params, headers=headers)

        resp.raise_for_status()
        return resp.json()
