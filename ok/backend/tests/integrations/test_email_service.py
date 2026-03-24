"""Tests for email OAuth service methods."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.integrations.exceptions import IntegrationAlreadyExistsError, OAuthFlowError
from src.integrations.models import IntegrationStatus, IntegrationType
from src.integrations.service import IntegrationService


@pytest.fixture
def mock_session():
    session = AsyncMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    return session


@pytest.fixture
def service(mock_session):
    return IntegrationService(session=mock_session, org_id="org_test_123")


class TestInitiateEmailGoogleOAuth:
    async def test_returns_google_oauth_url(self, service, mock_session):
        """Should return a Google OAuth URL with gmail.readonly scope."""
        # No existing integration
        result = AsyncMock()
        result.scalar_one_or_none = MagicMock(return_value=None)
        mock_session.execute = AsyncMock(return_value=result)

        with patch("src.integrations.service.get_redis") as mock_get_redis:
            mock_redis = AsyncMock()
            mock_get_redis.return_value = mock_redis

            url = await service.initiate_email_google_oauth()

        assert "accounts.google.com" in url
        assert "gmail.readonly" in url
        assert "access_type=offline" in url
        assert "prompt=consent" in url

    async def test_raises_if_active_integration_exists(self, service, mock_session):
        """Should raise IntegrationAlreadyExistsError if active integration exists."""
        existing = MagicMock()
        existing.status = IntegrationStatus.active
        result = AsyncMock()
        result.scalar_one_or_none = MagicMock(return_value=existing)
        mock_session.execute = AsyncMock(return_value=result)

        with pytest.raises(IntegrationAlreadyExistsError):
            await service.initiate_email_google_oauth()


class TestCompleteEmailGoogleOAuth:
    async def test_creates_integration(self, service, mock_session):
        """Should exchange code, encrypt tokens, create integration record."""
        # No existing integration
        result_none = AsyncMock()
        result_none.scalar_one_or_none = MagicMock(return_value=None)
        mock_session.execute = AsyncMock(return_value=result_none)

        token_data = {
            "access_token": "access_123",
            "refresh_token": "refresh_123",
            "expires_in": 3600,
            "token_type": "Bearer",
        }

        with (
            patch("src.integrations.service.get_redis") as mock_get_redis,
            patch.object(service, "_exchange_google_email_code", return_value=token_data),
            patch("src.integrations.service.encrypt_token", side_effect=lambda x: f"enc_{x}"),
        ):
            mock_redis = AsyncMock()
            mock_redis.get = AsyncMock(return_value=b"org_test_123")
            mock_redis.delete = AsyncMock()
            mock_get_redis.return_value = mock_redis

            integration = await service.complete_email_google_oauth(code="code123", state="state123")

        assert integration.integration_type == IntegrationType.email_google
        assert integration.status == IntegrationStatus.active

    async def test_raises_on_invalid_state(self, service):
        """Should raise OAuthFlowError if state token is invalid."""
        with patch("src.integrations.service.get_redis") as mock_get_redis:
            mock_redis = AsyncMock()
            mock_redis.get = AsyncMock(return_value=None)
            mock_get_redis.return_value = mock_redis

            with pytest.raises(OAuthFlowError, match="Invalid or expired"):
                await service.complete_email_google_oauth(code="code", state="bad_state")


class TestInitiateEmailMicrosoftOAuth:
    async def test_returns_microsoft_oauth_url(self, service, mock_session):
        """Should return a Microsoft OAuth URL with Mail.Read offline_access scopes."""
        result = AsyncMock()
        result.scalar_one_or_none = MagicMock(return_value=None)
        mock_session.execute = AsyncMock(return_value=result)

        with patch("src.integrations.service.get_redis") as mock_get_redis:
            mock_redis = AsyncMock()
            mock_get_redis.return_value = mock_redis

            url = await service.initiate_email_microsoft_oauth()

        assert "login.microsoftonline.com" in url
        assert "Mail.Read" in url
        assert "offline_access" in url

    async def test_raises_if_active_integration_exists(self, service, mock_session):
        existing = MagicMock()
        existing.status = IntegrationStatus.active
        result = AsyncMock()
        result.scalar_one_or_none = MagicMock(return_value=existing)
        mock_session.execute = AsyncMock(return_value=result)

        with pytest.raises(IntegrationAlreadyExistsError):
            await service.initiate_email_microsoft_oauth()


class TestCompleteEmailMicrosoftOAuth:
    async def test_creates_integration(self, service, mock_session):
        result_none = AsyncMock()
        result_none.scalar_one_or_none = MagicMock(return_value=None)
        mock_session.execute = AsyncMock(return_value=result_none)

        token_data = {
            "access_token": "ms_access_123",
            "refresh_token": "ms_refresh_123",
            "expires_in": 3600,
            "token_type": "Bearer",
        }

        with (
            patch("src.integrations.service.get_redis") as mock_get_redis,
            patch.object(service, "_exchange_microsoft_code", return_value=token_data),
            patch("src.integrations.service.encrypt_token", side_effect=lambda x: f"enc_{x}"),
        ):
            mock_redis = AsyncMock()
            mock_redis.get = AsyncMock(return_value=b"org_test_123")
            mock_redis.delete = AsyncMock()
            mock_get_redis.return_value = mock_redis

            integration = await service.complete_email_microsoft_oauth(code="code123", state="state123")

        assert integration.integration_type == IntegrationType.email_microsoft
        assert integration.status == IntegrationStatus.active

    async def test_raises_on_missing_refresh_token(self, service, mock_session):
        result_none = AsyncMock()
        result_none.scalar_one_or_none = MagicMock(return_value=None)
        mock_session.execute = AsyncMock(return_value=result_none)

        token_data = {"access_token": "access_only", "expires_in": 3600}

        with (
            patch("src.integrations.service.get_redis") as mock_get_redis,
            patch.object(service, "_exchange_microsoft_code", return_value=token_data),
        ):
            mock_redis = AsyncMock()
            mock_redis.get = AsyncMock(return_value=b"org_test_123")
            mock_redis.delete = AsyncMock()
            mock_get_redis.return_value = mock_redis

            with pytest.raises(OAuthFlowError, match="No refresh token"):
                await service.complete_email_microsoft_oauth(code="code", state="state")
