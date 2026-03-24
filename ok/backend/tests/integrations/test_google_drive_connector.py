"""Tests for the Google Drive connector."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from src.integrations.connectors.google_drive import (
    GOOGLE_DOCS_MIME_TYPE,
    MAX_FILE_SIZE_BYTES,
    GoogleDriveConnector,
)


@pytest.fixture
def connector():
    return GoogleDriveConnector()


@pytest.fixture
def mock_integration():
    mock = MagicMock()
    mock.id = "int_gd_123"
    mock.oauth_access_token = "encrypted_token"
    mock.config = {
        "folders": [
            {"id": "folder1", "name": "Team Docs", "selected": True, "last_sync_cursor": None},
            {"id": "folder2", "name": "Archive", "selected": False, "last_sync_cursor": None},
        ],
    }
    return mock


def _make_httpx_response(
    json_data: dict | None = None,
    status_code: int = 200,
    text: str | None = None,
    content: bytes | None = None,
) -> httpx.Response:
    """Create a mock httpx response with a request set so raise_for_status works."""
    request = httpx.Request("GET", "https://example.com")
    if json_data is not None:
        resp = httpx.Response(status_code=status_code, json=json_data, request=request)
    elif text is not None:
        resp = httpx.Response(status_code=status_code, text=text, request=request)
    elif content is not None:
        resp = httpx.Response(status_code=status_code, content=content, request=request)
    else:
        resp = httpx.Response(status_code=status_code, request=request)
    return resp


class TestListFolders:
    async def test_returns_folders(self, connector):
        """list_folders returns folder list from Google Drive API."""
        mock_resp = _make_httpx_response({
            "files": [
                {"id": "f1", "name": "Folder A", "parents": ["root"]},
                {"id": "f2", "name": "Folder B", "parents": ["root"]},
            ],
        })

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            folders = await connector.list_folders("test_token")

        assert len(folders) == 2
        assert folders[0]["id"] == "f1"
        assert folders[1]["name"] == "Folder B"

    async def test_handles_pagination(self, connector):
        """list_folders handles nextPageToken pagination."""
        page1 = _make_httpx_response({
            "files": [{"id": "f1", "name": "Folder A"}],
            "nextPageToken": "page2_token",
        })
        page2 = _make_httpx_response({
            "files": [{"id": "f2", "name": "Folder B"}],
        })

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[page1, page2])
            mock_client_cls.return_value = mock_client

            folders = await connector.list_folders("test_token")

        assert len(folders) == 2
        assert mock_client.get.call_count == 2


class TestFetchFilesInFolder:
    async def test_returns_files(self, connector):
        """fetch_files_in_folder returns file list from a folder."""
        docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        mock_resp = _make_httpx_response({
            "files": [
                {
                    "id": "file1", "name": "Doc.docx", "mimeType": docx_mime,
                    "modifiedTime": "2026-03-20T10:00:00Z",
                    "owners": [{"displayName": "Test User"}], "size": "1000",
                },
            ],
        })

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            files = await connector.fetch_files_in_folder("test_token", "folder1")

        assert len(files) == 1
        assert files[0]["name"] == "Doc.docx"

    async def test_with_modified_after_filter(self, connector):
        """fetch_files_in_folder includes modifiedTime filter."""
        mock_resp = _make_httpx_response({"files": []})

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            await connector.fetch_files_in_folder("test_token", "folder1", "2026-03-20T00:00:00Z")

        call_args = mock_client.get.call_args
        params = call_args.kwargs.get("params", {})
        assert "modifiedTime" in params["q"]


class TestDownloadFileContent:
    async def test_export_google_doc(self, connector):
        """download_file_content exports Google Docs as plain text."""
        mock_resp = _make_httpx_response(text="Hello from Google Doc")

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            content = await connector.download_file_content("test_token", "file1", GOOGLE_DOCS_MIME_TYPE)

        assert content == "Hello from Google Doc"
        call_args = mock_client.get.call_args
        assert "/export" in call_args.args[0]

    async def test_download_text_file(self, connector):
        """download_file_content downloads plain text files."""
        mock_resp = _make_httpx_response(text="Plain text content")

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            content = await connector.download_file_content("test_token", "file1", "text/plain")

        assert content == "Plain text content"

    async def test_download_binary_pdf(self, connector):
        """download_file_content downloads and extracts PDF files."""
        mock_resp = _make_httpx_response(content=b"fake pdf bytes")

        with patch("src.integrations.connectors.google_drive.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            with patch("src.ingestion.extractors.document.PdfExtractor") as mock_pdf:
                mock_pdf_instance = mock_pdf.return_value
                mock_pdf_instance.extract = AsyncMock(return_value="Extracted PDF text")
                content = await connector.download_file_content("test_token", "file1", "application/pdf")

        assert content == "Extracted PDF text"


class TestFetchContent:
    async def test_fetches_from_selected_folders_only(self, connector, mock_integration):
        """fetch_content only processes selected folders."""
        with patch.object(connector, "fetch_files_in_folder", new_callable=AsyncMock) as mock_fetch_files, \
             patch.object(connector, "download_file_content", new_callable=AsyncMock) as mock_download, \
             patch("src.integrations.connectors.google_drive.decrypt_token", return_value="decrypted_token"):
            mock_fetch_files.return_value = [{
                "id": "file1", "name": "Doc.txt", "mimeType": "text/plain",
                "modifiedTime": "2026-03-20T10:00:00Z",
                "owners": [{"displayName": "User", "emailAddress": "user@test.com"}],
                "size": "100",
            }]
            mock_download.return_value = "File content"

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 1
        assert records[0].content == "File content"
        assert records[0].metadata["file_name"] == "Doc.txt"
        assert records[0].metadata["folder_id"] == "folder1"
        # Only selected folder (folder1) should be queried
        mock_fetch_files.assert_called_once()
        call_args = mock_fetch_files.call_args
        assert call_args[0][1] == "folder1"  # folder_id

    async def test_skips_oversized_files(self, connector, mock_integration):
        """fetch_content skips files exceeding MAX_FILE_SIZE_BYTES."""
        with patch.object(connector, "fetch_files_in_folder", new_callable=AsyncMock) as mock_fetch_files, \
             patch.object(connector, "download_file_content", new_callable=AsyncMock) as mock_download, \
             patch("src.integrations.connectors.google_drive.decrypt_token", return_value="decrypted_token"):
            mock_fetch_files.return_value = [{
                "id": "big_file", "name": "Huge.pdf", "mimeType": "application/pdf",
                "modifiedTime": "2026-03-20T10:00:00Z", "owners": [],
                "size": str(MAX_FILE_SIZE_BYTES + 1),
            }]

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 0
        mock_download.assert_not_called()

    async def test_returns_empty_when_no_token(self, connector, mock_integration):
        """fetch_content returns empty list when no access token."""
        mock_integration.oauth_access_token = None
        records = await connector.fetch_content(mock_integration)
        assert records == []

    async def test_updates_sync_cursor(self, connector, mock_integration):
        """fetch_content updates folder sync cursor after fetching files."""
        with patch.object(connector, "fetch_files_in_folder", new_callable=AsyncMock) as mock_fetch_files, \
             patch.object(connector, "download_file_content", new_callable=AsyncMock) as mock_download, \
             patch("src.integrations.connectors.google_drive.decrypt_token", return_value="decrypted_token"):
            mock_fetch_files.return_value = [{
                "id": "file1", "name": "Doc.txt", "mimeType": "text/plain",
                "modifiedTime": "2026-03-20T10:00:00Z", "owners": [], "size": "100",
            }]
            mock_download.return_value = "Content"

            await connector.fetch_content(mock_integration)

        selected_folder = mock_integration.config["folders"][0]
        assert selected_folder["last_sync_cursor"] is not None


class TestListAvailableSources:
    async def test_returns_source_info_list(self, connector, mock_integration):
        """list_available_sources returns SourceInfo list from Drive folders."""
        with patch.object(connector, "list_folders", new_callable=AsyncMock) as mock_list, \
             patch("src.integrations.connectors.google_drive.decrypt_token", return_value="decrypted_token"):
            mock_list.return_value = [
                {"id": "f1", "name": "Folder A", "parents": ["root"]},
            ]

            sources = await connector.list_available_sources(mock_integration)

        assert len(sources) == 1
        assert sources[0].id == "f1"
        assert sources[0].name == "Folder A"
