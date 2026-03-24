"""Tests for Google Drive background jobs."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.integrations.models import IntegrationStatus, IntegrationType
from src.integrations.tasks import (
    _refresh_google_token,
    _refresh_slack_token,
    refresh_oauth_token,
    sync_google_drive_files,
)


@pytest.fixture
def mock_ctx():
    return {"job_id": "test_job_123", "job_try": 1}


def _make_mock_integration(
    integration_type=IntegrationType.google_drive,
    status=IntegrationStatus.active,
    **kwargs,
):
    mock = MagicMock()
    mock.id = kwargs.get("id", "int_gd_123")
    mock.org_id = kwargs.get("org_id", "org_test123")
    mock.integration_type = integration_type
    mock.status = status
    mock.config = kwargs.get("config", {
        "folders": [
            {"id": "f1", "name": "Docs", "selected": True, "last_sync_cursor": None},
        ],
    })
    mock.oauth_access_token = kwargs.get("oauth_access_token", "encrypted_token")
    mock.oauth_refresh_token = kwargs.get("oauth_refresh_token", "encrypted_refresh")
    mock.token_expires_at = kwargs.get("token_expires_at", "2026-03-23T09:30:00+00:00")
    return mock


class TestSyncGoogleDriveFiles:
    async def test_fetches_and_stores_files(self, mock_ctx):
        """sync_google_drive_files fetches documents and creates ingestion sources."""
        mock_integration = _make_mock_integration()
        mock_session = AsyncMock()

        # Mock the result of session.execute to return our mock integration
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        mock_session.execute = AsyncMock(return_value=mock_result)

        from src.integrations.connectors.base import IngestionRecord

        mock_records = [
            IngestionRecord(content="Doc content", metadata={"file_name": "test.txt"}),
        ]

        with patch("src.integrations.tasks._get_session", return_value=mock_session), \
             patch("src.integrations.connectors.google_drive.GoogleDriveConnector") as mock_connector_cls, \
             patch("src.integrations.tasks.enqueue_entity_extraction", new_callable=AsyncMock), \
             patch("src.integrations.tasks.flag_modified"):
            mock_connector = mock_connector_cls.return_value
            mock_connector.fetch_content = AsyncMock(return_value=mock_records)

            result = await sync_google_drive_files(mock_ctx, "org_test123", "int_gd_123")

        assert result["status"] == "completed"
        assert result["files_ingested"] == 1
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    async def test_skips_inactive_integration(self, mock_ctx):
        """sync_google_drive_files skips if integration is not found or inactive."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("src.integrations.tasks._get_session", return_value=mock_session):
            result = await sync_google_drive_files(mock_ctx, "org_test123", "int_gd_123")

        assert result["status"] == "skipped"


def _make_httpx_response(json_data: dict, status_code: int = 200):
    import httpx
    request = httpx.Request("POST", "https://example.com")
    return httpx.Response(
        status_code=status_code, json=json_data, request=request,
    )


class TestRefreshGoogleToken:
    async def test_refreshes_successfully(self):
        """_refresh_google_token returns token data on success."""
        mock_resp = _make_httpx_response({
            "access_token": "new_access_token",
            "expires_in": 3600,
            "token_type": "Bearer",
        })

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            data = await _refresh_google_token("test_refresh_token")

        assert data["access_token"] == "new_access_token"
        assert "_error" not in data

    async def test_returns_error_on_failure(self):
        """_refresh_google_token returns error dict on failure."""
        mock_resp = _make_httpx_response({"error": "invalid_grant"}, status_code=400)

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            data = await _refresh_google_token("bad_refresh_token")

        assert data["_error"] == "invalid_grant"


class TestRefreshSlackToken:
    async def test_refreshes_successfully(self):
        """_refresh_slack_token returns token data on success."""
        mock_resp = _make_httpx_response({
            "ok": True,
            "access_token": "xoxb-new-token",
        })

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            data = await _refresh_slack_token("test_refresh_token")

        assert data["access_token"] == "xoxb-new-token"
        assert "_error" not in data

    async def test_returns_error_on_failure(self):
        """_refresh_slack_token returns error dict on Slack API failure."""
        mock_resp = _make_httpx_response({"ok": False, "error": "token_revoked"})

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client

            data = await _refresh_slack_token("bad_token")

        assert data["_error"] == "token_revoked"


class TestRefreshOAuthTokenGoogleDrive:
    async def test_handles_google_drive_integration(self, mock_ctx):
        """refresh_oauth_token routes to Google token refresh for Google Drive integrations."""
        mock_integration = _make_mock_integration(
            integration_type=IntegrationType.google_drive,
            token_expires_at="2026-03-23T09:00:00+00:00",  # Near expiry
        )
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("src.integrations.tasks._get_session", return_value=mock_session), \
             patch("src.integrations.tasks.decrypt_token", return_value="decrypted_refresh"), \
             patch("src.integrations.tasks.encrypt_token", side_effect=lambda x: f"enc_{x}"), \
             patch("src.integrations.tasks._refresh_google_token", new_callable=AsyncMock) as mock_refresh, \
             patch("src.integrations.tasks.datetime") as mock_dt:
            # Make datetime.now return a time close to expiry
            from datetime import UTC, datetime
            mock_dt.now.return_value = datetime(2026, 3, 23, 8, 30, 0, tzinfo=UTC)
            mock_dt.fromisoformat = datetime.fromisoformat
            mock_dt.fromtimestamp = datetime.fromtimestamp
            mock_dt.side_effect = lambda *args, **kw: datetime(*args, **kw)
            mock_refresh.return_value = {
                "access_token": "new_google_token",
                "expires_in": 3600,
            }

            result = await refresh_oauth_token(mock_ctx, "org_test123", "int_gd_123")

        assert result["status"] == "refreshed"
        mock_refresh.assert_called_once_with("decrypted_refresh")
