import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from src.main import app

WEBHOOK_SECRET = "whsec_testingkey123456789012345678901"


@pytest.fixture
def mock_webhook_verify():
    """Mock Svix webhook verification to always pass."""
    with patch("src.auth.router.Webhook") as mock_cls:
        mock_instance = mock_cls.return_value
        mock_instance.verify = lambda body, headers: json.loads(body)
        with patch("src.auth.router.settings") as mock_settings:
            mock_settings.clerk_webhook_secret = WEBHOOK_SECRET
            yield mock_instance


@pytest.fixture
def mock_redis():
    """Mock Redis for webhook tests."""
    mock = AsyncMock()
    mock.set = AsyncMock()
    mock.get = AsyncMock(return_value=None)
    with patch("src.auth.service.get_redis_client", return_value=mock):
        yield mock


class TestClerkWebhook:
    @pytest.mark.asyncio
    async def test_user_created_caches_in_redis(self, mock_webhook_verify, mock_redis) -> None:
        payload = {
            "type": "user.created",
            "data": {
                "id": "user_clerk_123",
                "email_addresses": [{"email_address": "test@example.com"}],
                "first_name": "Test",
                "last_name": "User",
            },
            "object": "event",
        }
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/webhooks/clerk",
                content=json.dumps(payload),
                headers={"content-type": "application/json"},
            )
        assert response.status_code == 200
        mock_redis.set.assert_called_once()
        call_args = mock_redis.set.call_args
        assert "clerk:pending_user:user_clerk_123" in str(call_args)

    @pytest.mark.asyncio
    async def test_organization_created_calls_service(self, mock_webhook_verify, mock_redis) -> None:
        payload = {
            "type": "organization.created",
            "data": {
                "id": "org_clerk_456",
                "name": "Test Org",
                "slug": "test-org",
            },
            "object": "event",
        }
        with patch("src.auth.router._handle_organization_created", new_callable=AsyncMock) as mock_handler:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/webhooks/clerk",
                    content=json.dumps(payload),
                    headers={"content-type": "application/json"},
                )
            assert response.status_code == 200
            mock_handler.assert_called_once_with(payload["data"])

    @pytest.mark.asyncio
    async def test_membership_created_calls_service(self, mock_webhook_verify, mock_redis) -> None:
        payload = {
            "type": "organizationMembership.created",
            "data": {
                "id": "mem_789",
                "organization": {"id": "org_clerk_456"},
                "public_user_data": {
                    "user_id": "user_clerk_123",
                    "identifier": "test@example.com",
                    "first_name": "Test",
                    "last_name": "User",
                },
                "role": "org:admin",
            },
            "object": "event",
        }
        with patch("src.auth.router._handle_membership_created", new_callable=AsyncMock) as mock_handler:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/webhooks/clerk",
                    content=json.dumps(payload),
                    headers={"content-type": "application/json"},
                )
            assert response.status_code == 200
            mock_handler.assert_called_once_with(payload["data"])

    @pytest.mark.asyncio
    async def test_unknown_event_returns_200(self, mock_webhook_verify, mock_redis) -> None:
        payload = {
            "type": "user.updated",
            "data": {"id": "user_123"},
            "object": "event",
        }
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/webhooks/clerk",
                content=json.dumps(payload),
                headers={"content-type": "application/json"},
            )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_deferred_events_return_200(self, mock_webhook_verify, mock_redis) -> None:
        """Events deferred to Story 1.4 should be acknowledged but not processed."""
        for event_type in [
            "user.deleted",
            "organizationMembership.updated",
            "organizationMembership.deleted",
        ]:
            payload = {"type": event_type, "data": {"id": "test"}, "object": "event"}
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/webhooks/clerk",
                    content=json.dumps(payload),
                    headers={"content-type": "application/json"},
                )
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_invalid_signature_returns_400(self) -> None:
        with patch("src.auth.router.settings") as mock_settings:
            mock_settings.clerk_webhook_secret = WEBHOOK_SECRET
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/webhooks/clerk",
                    content=json.dumps({"type": "user.created", "data": {}}),
                    headers={
                        "content-type": "application/json",
                        "svix-id": "bad",
                        "svix-timestamp": "0",
                        "svix-signature": "v1,badsignature",
                    },
                )
            assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_missing_webhook_secret_returns_500(self) -> None:
        with patch("src.auth.router.settings") as mock_settings:
            mock_settings.clerk_webhook_secret = ""
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/webhooks/clerk",
                    content=json.dumps({"type": "test", "data": {}}),
                    headers={"content-type": "application/json"},
                )
            assert response.status_code == 500
