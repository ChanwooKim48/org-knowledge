"""Tests for email sync and token refresh background jobs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from src.integrations.models import IntegrationStatus, IntegrationType
from src.integrations.tasks import (
    _refresh_email_google_token,
    _refresh_email_microsoft_token,
    refresh_oauth_token,
    sync_all_email_integrations,
    sync_email_google,
    sync_email_microsoft,
)


def _make_mock_integration(
    integration_type: IntegrationType,
    has_cursor: bool = False,
) -> MagicMock:
    mock = MagicMock()
    mock.id = "int_test_123"
    mock.org_id = "org_test"
    mock.integration_type = integration_type
    mock.status = IntegrationStatus.active
    mock.oauth_access_token = "encrypted_access"
    mock.oauth_refresh_token = "encrypted_refresh"
    mock.token_expires_at = (datetime.now(UTC) + timedelta(minutes=30)).isoformat()
    mock.config = {
        "last_sync_cursor": "1742688000" if has_cursor else None,
        "last_sync_timestamp": None,
    }
    return mock


class TestSyncEmailGoogle:
    async def test_fetches_and_stores_emails(self):
        from src.integrations.connectors.base import IngestionRecord

        mock_records = [
            IngestionRecord(
                content="Email body text",
                metadata={
                    "subject": "Test",
                    "from_email": "a@b.com",
                    "body_type": "text/plain",
                },
            ),
        ]

        mock_integration = _make_mock_integration(IntegrationType.email_google)

        with (
            patch("src.integrations.tasks._get_session") as mock_get_session,
            patch("src.integrations.tasks.enqueue_entity_extraction") as mock_enqueue,
        ):
            mock_session = AsyncMock()
            mock_result = AsyncMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=mock_integration)
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.add = MagicMock()
            mock_session.flush = AsyncMock()
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.close = AsyncMock()
            mock_get_session.return_value = mock_session

            with patch(
                "src.integrations.connectors.email_google.EmailGoogleConnector"
            ) as mock_connector_cls:
                mock_connector = AsyncMock()
                mock_connector.fetch_content = AsyncMock(return_value=mock_records)
                mock_connector_cls.return_value = mock_connector

                with patch("src.ingestion.extractors.email.EmailExtractor") as mock_extractor_cls:
                    mock_extractor = MagicMock()
                    mock_extractor.extract_email = MagicMock(return_value="Clean text")
                    mock_extractor_cls.return_value = mock_extractor

                    result = await sync_email_google(
                        {"job_try": 1}, "org_test", "int_test_123"
                    )

            assert result["status"] == "completed"
            assert result["emails_ingested"] == 1
            mock_enqueue.assert_called_once()

    async def test_skips_inactive_integration(self):
        with patch("src.integrations.tasks._get_session") as mock_get_session:
            mock_session = AsyncMock()
            mock_result = AsyncMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=None)
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.close = AsyncMock()
            mock_get_session.return_value = mock_session

            result = await sync_email_google({"job_try": 1}, "org_test", "missing")

        assert result["status"] == "skipped"


class TestSyncEmailMicrosoft:
    async def test_fetches_and_stores_emails(self):
        from src.integrations.connectors.base import IngestionRecord

        mock_records = [
            IngestionRecord(
                content="<p>HTML body</p>",
                metadata={
                    "subject": "Test MS",
                    "from_email": "a@ms.com",
                    "body_content_type": "html",
                },
            ),
        ]

        mock_integration = _make_mock_integration(IntegrationType.email_microsoft)

        with (
            patch("src.integrations.tasks._get_session") as mock_get_session,
            patch("src.integrations.tasks.enqueue_entity_extraction") as mock_enqueue,
        ):
            mock_session = AsyncMock()
            mock_result = AsyncMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=mock_integration)
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.add = MagicMock()
            mock_session.flush = AsyncMock()
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.close = AsyncMock()
            mock_get_session.return_value = mock_session

            with patch(
                "src.integrations.connectors.email_microsoft.EmailMicrosoftConnector"
            ) as mock_connector_cls:
                mock_connector = AsyncMock()
                mock_connector.fetch_content = AsyncMock(return_value=mock_records)
                mock_connector_cls.return_value = mock_connector

                with patch("src.ingestion.extractors.email.EmailExtractor") as mock_extractor_cls:
                    mock_extractor = MagicMock()
                    mock_extractor.extract_email = MagicMock(return_value="Clean text")
                    mock_extractor_cls.return_value = mock_extractor

                    result = await sync_email_microsoft(
                        {"job_try": 1}, "org_test", "int_test_123"
                    )

            assert result["status"] == "completed"
            assert result["emails_ingested"] == 1
            mock_enqueue.assert_called_once()


class TestSyncAllEmailIntegrations:
    async def test_enqueues_both_types(self):
        mock_google = _make_mock_integration(IntegrationType.email_google)
        mock_microsoft = _make_mock_integration(IntegrationType.email_microsoft)
        mock_microsoft.id = "int_ms_456"
        mock_microsoft.integration_type = IntegrationType.email_microsoft

        with patch("src.integrations.tasks._get_session") as mock_get_session:
            mock_session = AsyncMock()
            mock_result = MagicMock()
            mock_scalars = MagicMock()
            mock_scalars.all.return_value = [mock_google, mock_microsoft]
            mock_result.scalars.return_value = mock_scalars
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.close = AsyncMock()
            mock_get_session.return_value = mock_session

            with (
                patch("src.core.redis.get_redis") as mock_get_redis,
                patch("arq.ArqRedis") as mock_arq_cls,
            ):
                mock_redis = AsyncMock()
                mock_get_redis.return_value = mock_redis
                mock_arq = AsyncMock()
                mock_arq.enqueue_job = AsyncMock()
                mock_arq_cls.return_value = mock_arq

                result = await sync_all_email_integrations({"job_try": 1})

        assert result["integrations_queued"] == 2


class TestRefreshEmailGoogleToken:
    async def test_returns_token_data(self):
        import httpx

        mock_resp_data = {"access_token": "new_access", "expires_in": 3600}
        mock_resp = httpx.Response(
            200,
            json=mock_resp_data,
            request=httpx.Request("POST", "https://oauth2.googleapis.com/token"),
        )

        with patch("httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            data = await _refresh_email_google_token("refresh_token_123")

        assert data["access_token"] == "new_access"

    async def test_returns_error_on_failure(self):
        import httpx

        mock_resp = httpx.Response(
            400,
            json={"error": "invalid_grant"},
            request=httpx.Request("POST", "https://oauth2.googleapis.com/token"),
        )

        with patch("httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            data = await _refresh_email_google_token("bad_token")

        assert "_error" in data


class TestRefreshEmailMicrosoftToken:
    async def test_returns_new_refresh_token(self):
        """CRITICAL: Microsoft rotates refresh tokens. Response includes new refresh_token."""
        import httpx

        mock_resp_data = {
            "access_token": "new_ms_access",
            "refresh_token": "new_ms_refresh",
            "expires_in": 3600,
        }
        mock_resp = httpx.Response(
            200,
            json=mock_resp_data,
            request=httpx.Request("POST", "https://login.microsoftonline.com/common/oauth2/v2.0/token"),
        )

        with patch("httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            data = await _refresh_email_microsoft_token("old_refresh_token")

        assert data["access_token"] == "new_ms_access"
        assert data["refresh_token"] == "new_ms_refresh"  # NEW refresh token

    async def test_returns_error_on_failure(self):
        import httpx

        mock_resp = httpx.Response(
            400,
            json={"error": "invalid_grant"},
            request=httpx.Request("POST", "https://login.microsoftonline.com/common/oauth2/v2.0/token"),
        )

        with patch("httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            data = await _refresh_email_microsoft_token("bad_token")

        assert "_error" in data


class TestRefreshOAuthTokenDispatch:
    async def test_dispatches_to_email_google(self):
        """refresh_oauth_token should call _refresh_email_google_token for EMAIL_GOOGLE."""
        mock_integration = _make_mock_integration(IntegrationType.email_google)

        with (
            patch("src.integrations.tasks._get_session") as mock_get_session,
            patch("src.integrations.tasks.decrypt_token", return_value="decrypted_refresh"),
            patch("src.integrations.tasks.encrypt_token", side_effect=lambda x: f"enc_{x}"),
            patch(
                "src.integrations.tasks._refresh_email_google_token",
                return_value={"access_token": "new_access", "expires_in": 3600},
            ) as mock_refresh,
        ):
            mock_session = AsyncMock()
            mock_result = AsyncMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=mock_integration)
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.close = AsyncMock()
            mock_get_session.return_value = mock_session

            result = await refresh_oauth_token({"job_try": 1}, "org_test", "int_test_123")

        assert result["status"] == "refreshed"
        mock_refresh.assert_called_once_with("decrypted_refresh")

    async def test_dispatches_to_email_microsoft_and_persists_new_refresh(self):
        """refresh_oauth_token MUST persist the new refresh token for Microsoft."""
        mock_integration = _make_mock_integration(IntegrationType.email_microsoft)

        with (
            patch("src.integrations.tasks._get_session") as mock_get_session,
            patch("src.integrations.tasks.decrypt_token", return_value="old_refresh"),
            patch("src.integrations.tasks.encrypt_token", side_effect=lambda x: f"enc_{x}"),
            patch(
                "src.integrations.tasks._refresh_email_microsoft_token",
                return_value={
                    "access_token": "new_ms_access",
                    "refresh_token": "new_ms_refresh",
                    "expires_in": 3600,
                },
            ),
        ):
            mock_session = AsyncMock()
            mock_result = AsyncMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=mock_integration)
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.close = AsyncMock()
            mock_get_session.return_value = mock_session

            result = await refresh_oauth_token({"job_try": 1}, "org_test", "int_test_123")

        assert result["status"] == "refreshed"
        # CRITICAL: new refresh token must be persisted
        assert mock_integration.oauth_refresh_token == "enc_new_ms_refresh"
        assert mock_integration.oauth_access_token == "enc_new_ms_access"
