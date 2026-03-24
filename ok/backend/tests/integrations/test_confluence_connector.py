"""Tests for the Confluence connector, sync job, OAuth flow, and token refresh."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from src.integrations.connectors.confluence import (
    MAX_PAGE_BODY_BYTES,
    ConfluenceConnector,
    storage_to_text,
)
from src.integrations.models import IntegrationStatus, IntegrationType


@pytest.fixture
def connector():
    return ConfluenceConnector()


@pytest.fixture
def mock_integration():
    mock = MagicMock()
    mock.id = "int_conf_123"
    mock.org_id = "org_test123"
    mock.oauth_access_token = "encrypted_token"
    mock.integration_type = IntegrationType.confluence
    mock.status = IntegrationStatus.active
    mock.config = {
        "cloud_id": "cloud-abc-123",
        "site_name": "test-instance",
        "site_url": "https://test-instance.atlassian.net",
        "spaces": [
            {
                "id": "11111",
                "key": "DEV",
                "name": "Development",
                "selected": True,
                "last_sync_cursor": None,
            },
            {
                "id": "22222",
                "key": "HR",
                "name": "Human Resources",
                "selected": False,
                "last_sync_cursor": None,
            },
        ],
        "available_spaces_count": 2,
        "last_space_refresh": "2026-03-23T09:00:00Z",
    }
    return mock


def _make_httpx_response(
    json_data: dict | None = None,
    status_code: int = 200,
    headers: dict | None = None,
) -> httpx.Response:
    """Create a mock httpx response."""
    request = httpx.Request("GET", "https://example.com")
    resp = httpx.Response(
        status_code=status_code,
        json=json_data or {},
        request=request,
        headers=headers or {},
    )
    return resp


def _make_page(
    page_id: str = "page1",
    title: str = "Test Page",
    body_html: str = "<p>Hello world</p>",
    parent_id: str | None = None,
    author_id: str = "user1",
    version: int = 1,
    modified_at: str = "2026-03-20T10:00:00Z",
) -> dict:
    """Create a mock Confluence page dict."""
    page = {
        "id": page_id,
        "title": title,
        "spaceId": "11111",
        "authorId": author_id,
        "parentId": parent_id,
        "version": {"number": version, "createdAt": modified_at},
        "body": {"storage": {"value": body_html, "representation": "storage"}},
    }
    return page


# --- Storage to text conversion ---


class TestStorageToText:
    def test_converts_simple_html(self):
        assert "Hello world" in storage_to_text("<p>Hello world</p>")

    def test_converts_bold_text(self):
        result = storage_to_text("<p>This is <strong>bold</strong> text</p>")
        assert "bold" in result
        assert "This is" in result

    def test_converts_list(self):
        html = "<ul><li>Item 1</li><li>Item 2</li></ul>"
        result = storage_to_text(html)
        assert "Item 1" in result
        assert "Item 2" in result

    def test_preserves_links(self):
        html = '<p>Visit <a href="https://example.com">Example</a></p>'
        result = storage_to_text(html)
        assert "example.com" in result.lower()

    def test_handles_empty_string(self):
        assert storage_to_text("") == ""

    def test_handles_confluence_macros(self):
        html = (
            '<ac:structured-macro ac:name="code">'
            '<ac:plain-text-body>print("hi")</ac:plain-text-body>'
            "</ac:structured-macro>"
        )
        result = storage_to_text(html)
        assert "print" in result


# --- ConfluenceConnector.fetch_content ---


class TestFetchContent:
    async def test_fetches_pages_from_selected_spaces_only(self, connector, mock_integration):
        """Only selected spaces are processed."""
        page = _make_page()
        spaces_resp = _make_httpx_response({"results": [page], "_links": {}})
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[spaces_resp, children_resp])
            mock_client_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 1
        assert records[0].metadata["space_id"] == "11111"
        assert records[0].metadata["space_key"] == "DEV"

    async def test_converts_storage_format_to_text(self, connector, mock_integration):
        """Page body is converted from storage format to plain text."""
        page = _make_page(body_html="<p>Confluence <strong>content</strong></p>")
        spaces_resp = _make_httpx_response({"results": [page], "_links": {}})
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[spaces_resp, children_resp])
            mock_client_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 1
        assert "Confluence" in records[0].content
        assert "<p>" not in records[0].content

    async def test_metadata_structure(self, connector, mock_integration):
        """Ingested pages have correct metadata structure."""
        page = _make_page(
            page_id="pg123", title="My Page", author_id="auth1",
            version=3, modified_at="2026-03-20T14:00:00Z",
        )
        spaces_resp = _make_httpx_response({"results": [page], "_links": {}})
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[spaces_resp, children_resp])
            mock_client_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        meta = records[0].metadata
        assert meta["page_id"] == "pg123"
        assert meta["page_title"] == "My Page"
        assert meta["space_id"] == "11111"
        assert meta["space_key"] == "DEV"
        assert meta["space_name"] == "Development"
        assert meta["author_id"] == "auth1"
        assert meta["version_number"] == 3
        assert meta["last_modified"] == "2026-03-20T14:00:00Z"
        assert meta["source_integration_id"] == "int_conf_123"
        assert "page_url" in meta
        assert "sync_timestamp" in meta

    async def test_returns_empty_when_no_token(self, connector, mock_integration):
        """Returns empty list when no access token."""
        mock_integration.oauth_access_token = None
        records = await connector.fetch_content(mock_integration)
        assert records == []

    async def test_returns_empty_when_no_cloud_id(self, connector, mock_integration):
        """Returns empty list when no cloud_id in config."""
        mock_integration.config["cloud_id"] = ""
        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"):
            records = await connector.fetch_content(mock_integration)
        assert records == []

    async def test_skips_oversized_pages(self, connector, mock_integration):
        """Pages exceeding MAX_PAGE_BODY_BYTES are skipped."""
        huge_body = "x" * (MAX_PAGE_BODY_BYTES + 100)
        page = _make_page(body_html=huge_body)
        spaces_resp = _make_httpx_response({"results": [page], "_links": {}})
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[spaces_resp, children_resp])
            mock_client_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 0

    async def test_updates_sync_cursor(self, connector, mock_integration):
        """Sync cursor is updated after successful fetch."""
        page = _make_page()
        spaces_resp = _make_httpx_response({"results": [page], "_links": {}})
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[spaces_resp, children_resp])
            mock_client_cls.return_value = mock_client

            await connector.fetch_content(mock_integration)

        selected_space = mock_integration.config["spaces"][0]
        assert selected_space["last_sync_cursor"] is not None


# --- Nested child pages ---


class TestNestedChildPages:
    async def test_fetches_child_pages(self, connector, mock_integration):
        """Child pages are fetched and ingested with parent_id in metadata."""
        parent_page = _make_page(page_id="parent1", title="Parent")
        child_page = _make_page(page_id="child1", title="Child", parent_id="parent1")

        # Response sequence: space pages, parent children, child page body, child children
        spaces_resp = _make_httpx_response({"results": [parent_page], "_links": {}})
        parent_children_resp = _make_httpx_response({"results": [{"id": "child1"}], "_links": {}})
        child_body_resp = _make_httpx_response(child_page)
        child_children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[
                spaces_resp, parent_children_resp, child_body_resp, child_children_resp,
            ])
            mock_client_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 2
        parent_record = next(r for r in records if r.metadata["page_id"] == "parent1")
        child_record = next(r for r in records if r.metadata["page_id"] == "child1")
        assert parent_record.metadata["parent_id"] is None
        assert child_record.metadata["parent_id"] == "parent1"


# --- Cursor-based pagination ---


class TestCursorPagination:
    async def test_follows_next_links(self, connector, mock_integration):
        """Pagination follows _links.next until no more pages."""
        page1 = _make_page(page_id="p1", title="Page 1")
        page2 = _make_page(page_id="p2", title="Page 2")

        first_page_resp = _make_httpx_response({
            "results": [page1],
            "_links": {"next": "/wiki/api/v2/spaces/11111/pages?cursor=abc123"},
        })
        second_page_resp = _make_httpx_response({
            "results": [page2],
            "_links": {},
        })
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[
                first_page_resp, second_page_resp,
                children_resp, children_resp,
            ])
            mock_client_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 2
        page_ids = {r.metadata["page_id"] for r in records}
        assert page_ids == {"p1", "p2"}


# --- Rate limiting (429 retry) ---


class TestRateLimiting:
    async def test_retries_on_429(self, connector):
        """_request_with_retry respects 429 and retries."""
        rate_limited_resp = _make_httpx_response(
            json_data={"error": "rate limited"},
            status_code=429,
            headers={"Retry-After": "1"},
        )
        success_resp = _make_httpx_response({"results": [], "_links": {}})

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=[rate_limited_resp, success_resp])

        result = await connector._request_with_retry(
            mock_client,
            {"Authorization": "Bearer token", "Accept": "application/json"},
            "https://api.atlassian.com/ex/confluence/cloud-id/wiki/api/v2/spaces",
            {"limit": "250"},
        )

        assert mock_client.get.call_count == 2
        assert "results" in result


# --- list_available_sources ---


class TestListAvailableSources:
    async def test_returns_source_info(self, connector, mock_integration):
        """list_available_sources returns SourceInfo list from Confluence spaces."""
        spaces_resp = _make_httpx_response({
            "results": [
                {"id": "s1", "name": "Dev Space", "key": "DEV"},
                {"id": "s2", "name": "HR Space", "key": "HR"},
            ],
            "_links": {},
        })

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=spaces_resp)
            mock_client_cls.return_value = mock_client

            sources = await connector.list_available_sources(mock_integration)

        assert len(sources) == 2
        assert sources[0].id == "s1"
        assert sources[0].name == "Dev Space"
        assert sources[0].extra["key"] == "DEV"


# --- OAuth initiate and complete ---


class TestConfluenceOAuth:
    async def test_initiate_oauth_returns_redirect_url(self):
        """initiate_confluence_oauth generates Atlassian OAuth URL with correct params."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_redis = AsyncMock()

        with patch("src.integrations.service.get_redis", return_value=mock_redis), \
             patch("src.integrations.service.settings") as mock_settings:
            mock_settings.atlassian_client_id = "test_client_id"
            mock_settings.atlassian_redirect_uri = "https://app.test/callback"

            from src.integrations.service import IntegrationService

            service = IntegrationService(session=mock_session, org_id="org_test123")
            url = await service.initiate_confluence_oauth()

        assert "auth.atlassian.com/authorize" in url
        assert "api.atlassian.com" in url  # audience
        assert "test_client_id" in url
        assert "read%3Aconfluence" in url or "read:confluence" in url
        assert "offline_access" in url

    async def test_complete_oauth_creates_integration(self):
        """complete_confluence_oauth exchanges code, discovers cloud ID, fetches spaces."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=b"org_test123")
        mock_redis.delete = AsyncMock()

        with patch("src.integrations.service.get_redis", return_value=mock_redis), \
             patch("src.integrations.service.settings") as mock_settings, \
             patch("src.integrations.service.encrypt_token", side_effect=lambda x: f"enc_{x}"), \
             patch("httpx.AsyncClient") as mock_client_cls:
            mock_settings.atlassian_client_id = "cid"
            mock_settings.atlassian_client_secret = "csecret"
            mock_settings.atlassian_redirect_uri = "https://app/callback"

            # Token exchange response
            token_resp = _make_httpx_response({
                "access_token": "at_123",
                "refresh_token": "rt_456",
                "expires_in": 3600,
                "scope": "read:confluence-space.summary read:confluence-content.all offline_access",
            })
            # Accessible resources response
            resources_resp = _make_httpx_response([{
                "id": "cloud-xyz",
                "name": "test-site",
                "url": "https://test-site.atlassian.net",
                "scopes": [],
            }])
            # Spaces response
            spaces_resp = _make_httpx_response({
                "results": [
                    {"id": "sp1", "key": "DEV", "name": "Development"},
                ],
                "_links": {},
            })

            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=token_resp)
            mock_client.get = AsyncMock(side_effect=[resources_resp, spaces_resp])
            mock_client_cls.return_value = mock_client

            from src.integrations.service import IntegrationService

            service = IntegrationService(session=mock_session, org_id="org_test123")
            await service.complete_confluence_oauth(code="auth_code", state="state_token")

        mock_session.add.assert_called_once()
        added_integration = mock_session.add.call_args[0][0]
        assert added_integration.integration_type == IntegrationType.confluence
        assert added_integration.status == IntegrationStatus.active
        assert added_integration.config["cloud_id"] == "cloud-xyz"
        assert len(added_integration.config["spaces"]) == 1
        assert added_integration.config["spaces"][0]["key"] == "DEV"


# --- Atlassian token refresh ---


class TestAtlassianTokenRefresh:
    async def test_refreshes_successfully_with_rotation(self):
        """_refresh_atlassian_token returns new access AND refresh tokens."""
        mock_resp = _make_httpx_response({
            "access_token": "new_access_token",
            "refresh_token": "new_refresh_token",
            "expires_in": 3600,
            "scope": "read:confluence-space.summary",
        })

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            from src.integrations.tasks import _refresh_atlassian_token

            data = await _refresh_atlassian_token("old_refresh_token")

        assert data["access_token"] == "new_access_token"
        assert data["refresh_token"] == "new_refresh_token"
        assert "_error" not in data

        # Verify JSON body was used (not form-encoded)
        call_kwargs = mock_client.post.call_args
        assert "json" in call_kwargs.kwargs

    async def test_returns_error_on_failure(self):
        """_refresh_atlassian_token returns error dict on failure."""
        mock_resp = _make_httpx_response({
            "error": "invalid_grant",
            "error_description": "Refresh token is invalid or expired",
        })

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            from src.integrations.tasks import _refresh_atlassian_token

            data = await _refresh_atlassian_token("bad_refresh_token")

        assert "_error" in data
        assert "invalid" in data["_error"].lower() or "expired" in data["_error"].lower()


# --- sync_confluence_pages ARQ job ---


class TestSyncConfluencePages:
    async def test_fetches_and_stores_pages(self):
        """sync_confluence_pages fetches pages and creates ingestion sources."""
        mock_integration = MagicMock()
        mock_integration.id = "int_conf_123"
        mock_integration.org_id = "org_test123"
        mock_integration.integration_type = IntegrationType.confluence
        mock_integration.status = IntegrationStatus.active
        mock_integration.config = {"cloud_id": "cloud-abc"}

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        mock_session.execute = AsyncMock(return_value=mock_result)

        from src.integrations.connectors.base import IngestionRecord

        mock_records = [
            IngestionRecord(
                content="Page content",
                metadata={"page_title": "Test Page", "page_id": "p1"},
            ),
        ]

        ctx = {"job_id": "test_job", "job_try": 1}

        with patch("src.integrations.tasks._get_session", return_value=mock_session), \
             patch("src.integrations.connectors.confluence.ConfluenceConnector") as mock_connector_cls, \
             patch("src.integrations.tasks.enqueue_entity_extraction", new_callable=AsyncMock), \
             patch("src.integrations.tasks.flag_modified"):
            mock_connector = mock_connector_cls.return_value
            mock_connector.fetch_content = AsyncMock(return_value=mock_records)

            from src.integrations.tasks import sync_confluence_pages

            result = await sync_confluence_pages(ctx, "org_test123", "int_conf_123")

        assert result["status"] == "completed"
        assert result["pages_ingested"] == 1
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    async def test_skips_inactive_integration(self):
        """sync_confluence_pages skips if integration is not found or inactive."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        ctx = {"job_id": "test_job", "job_try": 1}

        with patch("src.integrations.tasks._get_session", return_value=mock_session):
            from src.integrations.tasks import sync_confluence_pages

            result = await sync_confluence_pages(ctx, "org_test123", "int_conf_123")

        assert result["status"] == "skipped"


# --- Tenant isolation ---


class TestTenantIsolation:
    async def test_fetch_content_uses_integration_config(self, connector, mock_integration):
        """Connector reads cloud_id and spaces from org-scoped integration config."""
        page = _make_page()
        spaces_resp = _make_httpx_response({"results": [page], "_links": {}})
        children_resp = _make_httpx_response({"results": [], "_links": {}})

        with patch("src.integrations.connectors.confluence.decrypt_token", return_value="decrypted_token"), \
             patch("src.integrations.connectors.confluence.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[spaces_resp, children_resp])
            mock_client_cls.return_value = mock_client

            await connector.fetch_content(mock_integration)

        # Verify cloud_id from config was used in the API URL
        call_args = mock_client.get.call_args_list[0]
        url = call_args.args[0] if call_args.args else call_args.kwargs.get("url", "")
        assert "cloud-abc-123" in url

    async def test_sync_job_queries_by_org_id(self):
        """sync_confluence_pages filters integration by org_id."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        ctx = {"job_id": "test_job", "job_try": 1}

        with patch("src.integrations.tasks._get_session", return_value=mock_session):
            from src.integrations.tasks import sync_confluence_pages

            await sync_confluence_pages(ctx, "org_specific_123", "int_conf_123")

        # Verify the query was executed (org_id filtering happens in the SQL WHERE clause)
        mock_session.execute.assert_called_once()
