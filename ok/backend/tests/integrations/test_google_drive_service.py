"""Tests for Google Drive OAuth service methods."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.integrations.exceptions import IntegrationAlreadyExistsError, OAuthFlowError
from src.integrations.models import IntegrationStatus, IntegrationType
from src.integrations.service import IntegrationService


@pytest.fixture
def mock_session():
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.delete = AsyncMock()
    return session


@pytest.fixture
def service(mock_session):
    return IntegrationService(session=mock_session, org_id="org_test123")


class TestInitiateGoogleDriveOAuth:
    async def test_returns_google_authorize_url(self, service):
        """initiate_google_drive_oauth returns a properly formatted Google OAuth URL."""
        with patch.object(service, "_get_by_type", new_callable=AsyncMock, return_value=None), \
             patch("src.integrations.service.get_redis") as mock_get_redis, \
             patch("src.integrations.service.settings") as mock_settings:
            mock_redis = AsyncMock()
            mock_get_redis.return_value = mock_redis
            mock_settings.google_client_id = "test_client_id"
            mock_settings.google_redirect_uri = "http://localhost/callback"

            url = await service.initiate_google_drive_oauth()

        assert "accounts.google.com" in url
        assert "client_id=test_client_id" in url
        assert "drive.readonly" in url
        assert "access_type=offline" in url
        assert "prompt=consent" in url
        assert "response_type=code" in url
        mock_redis.set.assert_called_once()

    async def test_raises_on_duplicate_active_integration(self, service):
        """initiate_google_drive_oauth raises error if active Google Drive integration exists."""
        mock_existing = MagicMock()
        mock_existing.status = IntegrationStatus.active

        with patch.object(service, "_get_by_type", new_callable=AsyncMock, return_value=mock_existing):
            with pytest.raises(IntegrationAlreadyExistsError):
                await service.initiate_google_drive_oauth()

    async def test_allows_reconnect_after_disconnect(self, service):
        """initiate_google_drive_oauth allows re-connection if previous integration is disconnected."""
        mock_existing = MagicMock()
        mock_existing.status = IntegrationStatus.disconnected

        with patch.object(service, "_get_by_type", new_callable=AsyncMock, return_value=mock_existing), \
             patch("src.integrations.service.get_redis") as mock_get_redis, \
             patch("src.integrations.service.settings") as mock_settings:
            mock_redis = AsyncMock()
            mock_get_redis.return_value = mock_redis
            mock_settings.google_client_id = "test_id"
            mock_settings.google_redirect_uri = "http://localhost/callback"

            url = await service.initiate_google_drive_oauth()

        assert "accounts.google.com" in url


class TestCompleteGoogleDriveOAuth:
    async def test_exchanges_code_and_creates_integration(self, service, mock_session):
        """complete_google_drive_oauth creates an integration with encrypted tokens."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=b"org_test123")

        token_data = {
            "access_token": "ya29.test_access_token",
            "refresh_token": "1//test_refresh_token",
            "expires_in": 3600,
            "token_type": "Bearer",
            "scope": "https://www.googleapis.com/auth/drive.readonly",
        }

        folders = [
            {"id": "f1", "name": "Team Docs", "parents": ["root"]},
            {"id": "f2", "name": "Archives", "parents": ["root"]},
        ]

        with patch("src.integrations.service.get_redis", return_value=mock_redis), \
             patch.object(service, "_exchange_google_code", new_callable=AsyncMock, return_value=token_data), \
             patch.object(service, "_fetch_google_drive_folders", new_callable=AsyncMock, return_value=folders), \
             patch.object(service, "_get_by_type", new_callable=AsyncMock, return_value=None), \
             patch("src.integrations.service.encrypt_token", side_effect=lambda x: f"enc_{x}"):
            await service.complete_google_drive_oauth(code="test_code", state="test_state")

        mock_session.add.assert_called_once()
        added = mock_session.add.call_args[0][0]
        assert added.integration_type == IntegrationType.google_drive
        assert added.status == IntegrationStatus.active
        assert added.oauth_access_token == "enc_ya29.test_access_token"
        assert added.oauth_refresh_token == "enc_1//test_refresh_token"
        assert added.token_expires_at is not None
        assert len(added.config["folders"]) == 2
        assert added.config["available_folders_count"] == 2

    async def test_raises_on_invalid_state(self, service):
        """complete_google_drive_oauth raises on invalid/expired state token."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)

        with patch("src.integrations.service.get_redis", return_value=mock_redis):
            with pytest.raises(OAuthFlowError, match="Invalid or expired"):
                await service.complete_google_drive_oauth(code="test_code", state="bad_state")

    async def test_raises_on_org_mismatch(self, service):
        """complete_google_drive_oauth raises if state org_id doesn't match."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=b"other_org_id")

        with patch("src.integrations.service.get_redis", return_value=mock_redis):
            with pytest.raises(OAuthFlowError, match="does not match"):
                await service.complete_google_drive_oauth(code="test_code", state="test_state")

    async def test_raises_on_missing_refresh_token(self, service):
        """complete_google_drive_oauth raises if no refresh_token in response."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=b"org_test123")

        token_data = {"access_token": "ya29.test", "expires_in": 3600}

        with patch("src.integrations.service.get_redis", return_value=mock_redis), \
             patch.object(service, "_exchange_google_code", new_callable=AsyncMock, return_value=token_data):
            with pytest.raises(OAuthFlowError, match="No refresh token"):
                await service.complete_google_drive_oauth(code="test_code", state="test_state")

    async def test_removes_existing_disconnected_integration(self, service, mock_session):
        """complete_google_drive_oauth removes disconnected integration before creating new one."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=b"org_test123")
        mock_existing = MagicMock()

        token_response = {
            "access_token": "tok", "refresh_token": "ref", "expires_in": 3600,
        }
        with patch("src.integrations.service.get_redis", return_value=mock_redis), \
             patch.object(service, "_exchange_google_code", new_callable=AsyncMock, return_value=token_response), \
             patch.object(service, "_fetch_google_drive_folders", new_callable=AsyncMock, return_value=[]), \
             patch.object(service, "_get_by_type", new_callable=AsyncMock, return_value=mock_existing), \
             patch("src.integrations.service.encrypt_token", side_effect=lambda x: f"enc_{x}"):
            await service.complete_google_drive_oauth(code="test_code", state="test_state")

        mock_session.delete.assert_called_once_with(mock_existing)


class TestUpdateFolderConfig:
    async def test_updates_selected_folders(self, service, mock_session):
        """update_folder_config marks specified folders as selected."""
        mock_integration = MagicMock()
        mock_integration.config = {
            "folders": [
                {"id": "f1", "name": "Docs", "selected": False},
                {"id": "f2", "name": "Archive", "selected": False},
            ],
        }

        with patch.object(service, "get_integration", new_callable=AsyncMock, return_value=mock_integration), \
             patch("sqlalchemy.orm.attributes.flag_modified"):
            result = await service.update_folder_config("int_123", ["f1"])

        folders = result.config["folders"]
        assert folders[0]["selected"] is True
        assert folders[1]["selected"] is False
