"""Tests for integration background jobs."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.integrations.models import IntegrationStatus
from src.integrations.tasks import refresh_oauth_token, sync_slack_messages


@pytest.fixture
def mock_ctx():
    return {"job_id": "test_job_123", "job_try": 1}


@pytest.fixture
def _mock_get_session():
    """Mock _get_session to return an async mock session."""
    mock_session = AsyncMock()
    mock_session.close = AsyncMock()
    mock_session.rollback = AsyncMock()
    mock_session.commit = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.flush = AsyncMock()
    with patch("src.integrations.tasks._get_session", return_value=mock_session) :
        yield mock_session


class TestSyncSlackMessages:
    async def test_skips_when_integration_not_found(self, mock_ctx, _mock_get_session):
        """Sync job skips when integration is not active or not found."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        _mock_get_session.execute = AsyncMock(return_value=mock_result)

        result = await sync_slack_messages(mock_ctx, "org_test", "int_missing")
        assert result["status"] == "skipped"

    async def test_fetches_and_stores_messages(self, mock_ctx, _mock_get_session):
        """Sync job fetches messages via connector and creates ingestion sources."""
        mock_integration = MagicMock()
        mock_integration.id = "int_test"
        mock_integration.org_id = "org_test"
        mock_integration.status = IntegrationStatus.active
        mock_integration.config = {"channels": []}
        mock_integration.oauth_access_token = "enc_token"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        _mock_get_session.execute = AsyncMock(return_value=mock_result)

        from src.integrations.connectors.base import IngestionRecord
        mock_records = [
            IngestionRecord(
                content="Hello world",
                metadata={"channel_id": "C001", "message_count": 5},
            )
        ]

        with (
            patch("src.integrations.tasks.SlackConnector") as mock_connector_cls,
            patch("src.integrations.tasks.enqueue_entity_extraction", new_callable=AsyncMock),
            patch("src.integrations.tasks.flag_modified"),
        ):
            mock_connector_cls.return_value.fetch_content = AsyncMock(return_value=mock_records)
            result = await sync_slack_messages(mock_ctx, "org_test", "int_test")

        assert result["status"] == "completed"
        assert result["messages_ingested"] == 5
        _mock_get_session.add.assert_called_once()
        _mock_get_session.commit.assert_called_once()


class TestRefreshOAuthToken:
    async def test_skips_when_no_expiry(self, mock_ctx, _mock_get_session):
        """Refresh job skips when no expiry is configured."""
        mock_integration = MagicMock()
        mock_integration.id = "int_test"
        mock_integration.status = IntegrationStatus.active
        mock_integration.token_expires_at = None
        mock_integration.oauth_refresh_token = "enc_refresh"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        _mock_get_session.execute = AsyncMock(return_value=mock_result)

        result = await refresh_oauth_token(mock_ctx, "org_test", "int_test")
        assert result["status"] == "skipped"
        assert result["reason"] == "no_expiry"

    async def test_skips_when_no_refresh_token(self, mock_ctx, _mock_get_session):
        """Refresh job skips when no refresh token is available."""
        mock_integration = MagicMock()
        mock_integration.id = "int_test"
        mock_integration.status = IntegrationStatus.active
        mock_integration.token_expires_at = "2026-03-23T10:00:00+00:00"
        mock_integration.oauth_refresh_token = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        _mock_get_session.execute = AsyncMock(return_value=mock_result)

        result = await refresh_oauth_token(mock_ctx, "org_test", "int_test")
        assert result["status"] == "skipped"
        assert result["reason"] == "no_refresh_token"

    async def test_skips_when_not_near_expiry(self, mock_ctx, _mock_get_session):
        """Refresh job skips when token is not close to expiring."""
        from datetime import UTC, datetime, timedelta

        future = (datetime.now(UTC) + timedelta(hours=5)).isoformat()
        mock_integration = MagicMock()
        mock_integration.id = "int_test"
        mock_integration.status = IntegrationStatus.active
        mock_integration.token_expires_at = future
        mock_integration.oauth_refresh_token = "enc_refresh"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_integration
        _mock_get_session.execute = AsyncMock(return_value=mock_result)

        result = await refresh_oauth_token(mock_ctx, "org_test", "int_test")
        assert result["status"] == "skipped"
        assert result["reason"] == "not_near_expiry"
