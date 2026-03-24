"""Google Drive connector — fetches documents from configured folders."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog

from src.integrations.connectors.base import BaseConnector, IngestionRecord, SourceInfo
from src.integrations.encryption import decrypt_token

logger = structlog.get_logger()

GOOGLE_DRIVE_API_BASE = "https://www.googleapis.com/drive/v3"

# Google Drive API rate limit: 1,000 queries per 100 seconds per user
FILE_DOWNLOAD_DELAY_SECONDS = 0.1

# Skip files larger than 10 MB to prevent memory issues
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

GOOGLE_DOCS_MIME_TYPE = "application/vnd.google-apps.document"

SUPPORTED_MIME_TYPES = [
    GOOGLE_DOCS_MIME_TYPE,
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
]


class GoogleDriveConnector(BaseConnector):
    """Connector for fetching documents from Google Drive folders."""

    async def fetch_content(
        self, integration: object, since_cursor: str | None = None
    ) -> list[IngestionRecord]:
        """Fetch documents from all selected folders since last sync.

        Returns a list of IngestionRecords, one per document.
        """
        config = integration.config or {}  # type: ignore[attr-defined]
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            logger.warning("google_drive_no_token", integration_id=integration.id)  # type: ignore[attr-defined]
            return []

        access_token = decrypt_token(encrypted_token)
        folders = config.get("folders", [])
        selected_folders = [f for f in folders if f.get("selected")]

        records: list[IngestionRecord] = []

        for folder_info in selected_folders:
            folder_id = folder_info["id"]
            modified_after = folder_info.get("last_sync_cursor") or since_cursor

            files = await self.fetch_files_in_folder(access_token, folder_id, modified_after)

            for file_meta in files:
                file_id = file_meta["id"]
                mime_type = file_meta.get("mimeType", "")
                file_size = int(file_meta.get("size", 0))

                # Skip oversized files (Google Docs don't report size — only check binary files)
                if mime_type != GOOGLE_DOCS_MIME_TYPE and file_size > MAX_FILE_SIZE_BYTES:
                    logger.warning(
                        "google_drive_file_too_large",
                        file_id=file_id,
                        file_name=file_meta.get("name"),
                        size_bytes=file_size,
                    )
                    continue

                try:
                    content = await self.download_file_content(access_token, file_id, mime_type)
                except httpx.HTTPStatusError:
                    logger.warning(
                        "google_drive_download_failed",
                        file_id=file_id,
                        file_name=file_meta.get("name"),
                    )
                    continue

                if not content:
                    continue

                owners = file_meta.get("owners", [{}])
                owner = owners[0] if owners else {}

                records.append(IngestionRecord(
                    content=content,
                    metadata={
                        "source_integration_id": integration.id,  # type: ignore[attr-defined]
                        "file_id": file_id,
                        "file_name": file_meta.get("name", ""),
                        "mime_type": mime_type,
                        "folder_id": folder_id,
                        "folder_name": folder_info.get("name", ""),
                        "author_email": owner.get("emailAddress", ""),
                        "author_name": owner.get("displayName", ""),
                        "last_modified": file_meta.get("modifiedTime", ""),
                        "file_size_bytes": file_size,
                        "sync_timestamp": datetime.now(UTC).isoformat(),
                    },
                ))

                # Rate limit delay between downloads
                await asyncio.sleep(FILE_DOWNLOAD_DELAY_SECONDS)

            # Update sync cursor to now for this folder
            if files:
                folder_info["last_sync_cursor"] = datetime.now(UTC).isoformat()

        return records

    async def list_available_sources(self, integration: object) -> list[SourceInfo]:
        """List available Google Drive folders for the integration."""
        encrypted_token = integration.oauth_access_token  # type: ignore[attr-defined]
        if not encrypted_token:
            return []

        access_token = decrypt_token(encrypted_token)
        folders = await self.list_folders(access_token)
        return [
            SourceInfo(
                id=f["id"],
                name=f.get("name", ""),
                extra={"parents": f.get("parents", [])},
            )
            for f in folders
        ]

    async def list_folders(self, access_token: str) -> list[dict[str, Any]]:
        """Fetch available folders from Google Drive."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            folders: list[dict[str, Any]] = []
            page_token = None
            while True:
                params: dict[str, str] = {
                    "q": "mimeType='application/vnd.google-apps.folder' and trashed=false",
                    "fields": "nextPageToken,files(id,name,parents)",
                    "pageSize": "100",
                }
                if page_token:
                    params["pageToken"] = page_token
                resp = await client.get(
                    f"{GOOGLE_DRIVE_API_BASE}/files",
                    params=params,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                data = resp.json()
                folders.extend(data.get("files", []))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
            return folders

    async def fetch_files_in_folder(
        self, access_token: str, folder_id: str, modified_after: str | None = None
    ) -> list[dict[str, Any]]:
        """List supported files in a folder, optionally filtered by modification time."""
        mime_filter = " or ".join(f"mimeType='{m}'" for m in SUPPORTED_MIME_TYPES)
        q_parts = [f"'{folder_id}' in parents", "trashed=false", f"({mime_filter})"]
        if modified_after:
            q_parts.append(f"modifiedTime > '{modified_after}'")
        q = " and ".join(q_parts)

        async with httpx.AsyncClient(timeout=15.0) as client:
            files: list[dict[str, Any]] = []
            page_token = None
            while True:
                params: dict[str, str] = {
                    "q": q,
                    "fields": "nextPageToken,files(id,name,mimeType,modifiedTime,owners,size)",
                    "pageSize": "100",
                    "orderBy": "modifiedTime",
                }
                if page_token:
                    params["pageToken"] = page_token
                resp = await client.get(
                    f"{GOOGLE_DRIVE_API_BASE}/files",
                    params=params,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                data = resp.json()
                files.extend(data.get("files", []))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
            return files

    async def download_file_content(
        self, access_token: str, file_id: str, mime_type: str
    ) -> str:
        """Download file content as text.

        Google Docs are exported as plain text.
        Binary files (.docx, .pdf, .txt) are downloaded as raw bytes then decoded.
        """
        if mime_type == GOOGLE_DOCS_MIME_TYPE:
            return await self._export_google_doc(access_token, file_id)
        if mime_type == "text/plain":
            return await self._download_text_file(access_token, file_id)
        # Binary files (.pdf, .docx) — download bytes and extract text
        return await self._download_binary_file(access_token, file_id, mime_type)

    async def _export_google_doc(self, access_token: str, file_id: str) -> str:
        """Export a Google Doc as plain text."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{GOOGLE_DRIVE_API_BASE}/files/{file_id}/export",
                params={"mimeType": "text/plain"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.text

    async def _download_text_file(self, access_token: str, file_id: str) -> str:
        """Download a plain text file."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{GOOGLE_DRIVE_API_BASE}/files/{file_id}",
                params={"alt": "media"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.text

    async def _download_binary_file(
        self, access_token: str, file_id: str, mime_type: str
    ) -> str:
        """Download a binary file and extract text using DocumentExtractor."""
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(
                f"{GOOGLE_DRIVE_API_BASE}/files/{file_id}",
                params={"alt": "media"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            file_bytes = resp.content

        # Use existing document extractors
        from src.ingestion.extractors.document import DocxExtractor, PdfExtractor

        if mime_type == "application/pdf":
            extractor = PdfExtractor()
        elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            extractor = DocxExtractor()
        else:
            return file_bytes.decode("utf-8", errors="replace")

        return await extractor.extract(file_bytes)
