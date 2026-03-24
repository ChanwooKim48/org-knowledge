"""Tests for IntegrationService."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.integrations.exceptions import IntegrationAlreadyExistsError, IntegrationNotFoundError, OAuthFlowError
from src.integrations.models import Integration, IntegrationStatus, IntegrationType
from src.integrations.service import IntegrationService


@pytest.fixture
def mock_session():
    """Create a mock async session."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.delete = AsyncMock()
    return session


@pytest.fixture
def service(mock_session):
    """Create IntegrationService with mock session."""
    return IntegrationService(session=mock_session, org_id="org_test123")


@pytest.fixture
def _mock_redis():
    """Mock Redis for state token operations."""
    mock_redis = AsyncMock()
    mock_redis.set = AsyncMock()
    mock_redis.get = AsyncMock(return_value=b"org_test123")
    mock_redis.delete = AsyncMock()
    with patch("src.integrations.service.get_redis", return_value=mock_redis):
        yield mock_redis


@pytest.fixture
def _mock_encryption():
    """Mock encryption functions."""
    with (
        patch("src.integrations.service.encrypt_token", side_effect=lambda x: f"encrypted_{x}"),
    ):
        yield


class TestInitiateSlackOAuth:
    async def test_returns_redirect_url_with_scopes(self, service, _mock_redis):
        """OAuth URL includes correct scopes and client_id."""
        # No existing integration
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        service.session.execute.return_value = mock_result

        with patch("src.integrations.service.settings") as mock_settings:
            mock_settings.slack_client_id = "test_client_id"
            mock_settings.slack_redirect_uri = "http://localhost/callback"

            url = await service.initiate_slack_oauth()

        assert "slack.com/oauth/v2/authorize" in url
        assert "client_id=test_client_id" in url
        assert "channels%3Ahistory" in url or "channels:history" in url
        assert "channels%3Aread" in url or "channels:read" in url
        assert "users%3Aread" in url or "users:read" in url

    async def test_raises_if_active_integration_exists(self, service, _mock_redis):
        """Raises IntegrationAlreadyExistsError if active Slack integration exists."""
        existing = MagicMock()
        existing.status = IntegrationStatus.active
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        service.session.execute.return_value = mock_result

        with pytest.raises(IntegrationAlreadyExistsError, match="Slack"):
            await service.initiate_slack_oauth()

    async def test_allows_reconnect_if_disconnected(self, service, _mock_redis):
        """Allows re-initiating OAuth if existing integration is disconnected."""
        existing = MagicMock()
        existing.status = IntegrationStatus.disconnected
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        service.session.execute.return_value = mock_result

        with patch("src.integrations.service.settings") as mock_settings:
            mock_settings.slack_client_id = "test"
            mock_settings.slack_redirect_uri = "http://test/callback"

            url = await service.initiate_slack_oauth()

        assert "slack.com/oauth/v2/authorize" in url


class TestCompleteSlackOAuth:
    async def test_exchanges_code_and_creates_integration(self, service, _mock_redis, _mock_encryption):
        """Successfully exchanges code, encrypts token, creates record."""
        # Mock: no existing integration
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        service.session.execute.return_value = mock_result

        slack_response = {
            "ok": True,
            "access_token": "xoxb-test-token",
            "team": {"id": "T123", "name": "Test Team"},
            "authed_user": {"id": "U123"},
        }

        mock_channels = [
            {"id": "C001", "name": "general"},
            {"id": "C002", "name": "random"},
        ]

        with (
            patch.object(service, "_exchange_slack_code", return_value=slack_response),
            patch.object(service, "_fetch_slack_channels", return_value=mock_channels),
        ):
            integration = await service.complete_slack_oauth(code="test_code", state="test_state")

        assert integration.integration_type == IntegrationType.slack
        assert integration.status == IntegrationStatus.active
        assert integration.oauth_access_token == "encrypted_xoxb-test-token"
        service.session.add.assert_called_once()
        service.session.commit.assert_called_once()

    async def test_invalid_state_raises(self, service):
        """Raises OAuthFlowError for invalid state token."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        with patch("src.integrations.service.get_redis", return_value=mock_redis):
            with pytest.raises(OAuthFlowError, match="Invalid or expired"):
                await service.complete_slack_oauth(code="test", state="bad_state")

    async def test_mismatched_org_raises(self, service):
        """Raises OAuthFlowError if state token org doesn't match."""
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=b"different_org")
        with patch("src.integrations.service.get_redis", return_value=mock_redis):
            with pytest.raises(OAuthFlowError, match="does not match"):
                await service.complete_slack_oauth(code="test", state="valid_state")


class TestGetIntegration:
    async def test_returns_integration(self, service):
        """Returns integration when found."""
        mock_integration = MagicMock(spec=Integration)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        service.session.execute.return_value = mock_result

        result = await service.get_integration("int_123")
        assert result is mock_integration

    async def test_raises_not_found(self, service):
        """Raises IntegrationNotFoundError when not found."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        service.session.execute.return_value = mock_result

        with pytest.raises(IntegrationNotFoundError, match="int_999"):
            await service.get_integration("int_999")


class TestDisconnect:
    async def test_clears_tokens_and_sets_disconnected(self, service):
        """Disconnect clears tokens and sets status to disconnected."""
        mock_integration = MagicMock(spec=Integration)
        mock_integration.id = "int_123"
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        service.session.execute.return_value = mock_result

        await service.disconnect("int_123")

        assert mock_integration.oauth_access_token is None
        assert mock_integration.oauth_refresh_token is None
        assert mock_integration.token_expires_at is None
        assert mock_integration.status == IntegrationStatus.disconnected
        service.session.commit.assert_called_once()


class TestUpdateConfig:
    async def test_updates_selected_channels(self, service):
        """update_config sets selected=True for specified channel IDs."""
        mock_integration = MagicMock(spec=Integration)
        mock_integration.id = "int_123"
        mock_integration.config = {
            "channels": [
                {"id": "C001", "name": "general", "selected": False},
                {"id": "C002", "name": "random", "selected": False},
                {"id": "C003", "name": "dev", "selected": False},
            ]
        }
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        service.session.execute.return_value = mock_result

        with patch("sqlalchemy.orm.attributes.flag_modified"):
            await service.update_config("int_123", ["C001", "C003"])

        channels = mock_integration.config["channels"]
        assert channels[0]["selected"] is True   # C001
        assert channels[1]["selected"] is False   # C002
        assert channels[2]["selected"] is True    # C003
