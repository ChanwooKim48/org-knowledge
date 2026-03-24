"""Tests for integration API endpoints."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from src.core.dependencies import OrgContext, get_scoped_session
from src.integrations.dependencies import require_admin
from src.integrations.models import Integration, IntegrationStatus, IntegrationType
from src.main import app


def _mock_scoped_session():
    """Return a mock scoped session for dependency override."""
    return AsyncMock()


def _make_org_context(role: str = "admin") -> OrgContext:
    return OrgContext(org_id="org_test123", user_id="user_test456", role=role)


def _make_mock_integration(**kwargs) -> MagicMock:
    defaults = {
        "id": "int_abc123",
        "integration_type": IntegrationType.slack,
        "status": IntegrationStatus.active,
        "config": {"team_name": "Test Team", "channels": []},
        "created_at": None,
        "updated_at": None,
        "oauth_access_token": "encrypted_token",
        "oauth_refresh_token": None,
        "token_expires_at": None,
        "org_id": "org_test123",
    }
    defaults.update(kwargs)
    mock = MagicMock(spec=Integration)
    for k, v in defaults.items():
        setattr(mock, k, v)
    return mock


@pytest.fixture
def admin_context():
    return _make_org_context("admin")


@pytest.fixture
def member_context():
    return _make_org_context("member")


@pytest.fixture
async def admin_client(admin_context):
    """Test client with admin context and mock session injected."""
    app.dependency_overrides[require_admin] = lambda: admin_context
    app.dependency_overrides[get_scoped_session] = _mock_scoped_session
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    app.dependency_overrides.pop(require_admin, None)
    app.dependency_overrides.pop(get_scoped_session, None)


@pytest.fixture
async def member_client(member_context):
    """Test client with member context — should get 403."""
    async def _require_admin_member():
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Admin or owner role required for integration management")

    app.dependency_overrides[require_admin] = _require_admin_member
    app.dependency_overrides[get_scoped_session] = _mock_scoped_session
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    app.dependency_overrides.pop(require_admin, None)
    app.dependency_overrides.pop(get_scoped_session, None)


class TestSlackConnect:
    async def test_returns_redirect_url(self, admin_client):
        """POST /integrations/slack/connect returns redirect URL for admin."""
        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.initiate_slack_oauth = AsyncMock(
                return_value="https://slack.com/oauth/v2/authorize?client_id=test"
            )
            resp = await admin_client.post("/api/v1/integrations/slack/connect")

        assert resp.status_code == 200
        data = resp.json()
        assert "redirect_url" in data
        assert "slack.com" in data["redirect_url"]

    async def test_member_gets_403(self, member_client):
        """Non-admin users get 403 on connect."""
        resp = await member_client.post("/api/v1/integrations/slack/connect")
        assert resp.status_code == 403


class TestSlackCallback:
    async def test_callback_creates_integration(self, admin_client):
        """GET /integrations/slack/callback exchanges code and returns integration."""
        mock_integration = _make_mock_integration()

        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.complete_slack_oauth = AsyncMock(return_value=mock_integration)
            resp = await admin_client.get(
                "/api/v1/integrations/slack/callback",
                params={"code": "test_code", "state": "test_state"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "int_abc123"
        assert data["integration_type"] == "slack"
        assert data["status"] == "active"
        # CRITICAL: No tokens in response
        assert "oauth_access_token" not in data
        assert "oauth_refresh_token" not in data


class TestListIntegrations:
    async def test_returns_integration_list(self, admin_client):
        """GET /integrations returns list of org integrations."""
        mock_integrations = [_make_mock_integration()]

        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.list_integrations = AsyncMock(return_value=mock_integrations)
            resp = await admin_client.get("/api/v1/integrations")

        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert len(data["items"]) == 1

    async def test_returns_empty_list(self, admin_client):
        """GET /integrations returns empty list when no integrations."""
        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.list_integrations = AsyncMock(return_value=[])
            resp = await admin_client.get("/api/v1/integrations")

        assert resp.status_code == 200
        assert resp.json()["items"] == []


class TestGetIntegration:
    async def test_returns_integration(self, admin_client):
        """GET /integrations/{id} returns single integration."""
        mock_integration = _make_mock_integration()

        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.get_integration = AsyncMock(return_value=mock_integration)
            resp = await admin_client.get("/api/v1/integrations/int_abc123")

        assert resp.status_code == 200
        assert resp.json()["id"] == "int_abc123"


class TestUpdateConfig:
    async def test_updates_channel_config(self, admin_client):
        """PUT /integrations/{id}/config updates scoped channels."""
        mock_integration = _make_mock_integration()

        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.update_config = AsyncMock(return_value=mock_integration)
            resp = await admin_client.put(
                "/api/v1/integrations/int_abc123/config",
                json={"channel_ids": ["C001", "C002"]},
            )

        assert resp.status_code == 200


class TestDisconnect:
    async def test_disconnect_returns_204(self, admin_client):
        """DELETE /integrations/{id} disconnects and returns 204."""
        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.disconnect = AsyncMock()
            resp = await admin_client.delete("/api/v1/integrations/int_abc123")

        assert resp.status_code == 204

    async def test_member_gets_403_on_disconnect(self, member_client):
        """Non-admin users get 403 on disconnect."""
        resp = await member_client.delete("/api/v1/integrations/int_abc123")
        assert resp.status_code == 403


class TestAuthRequired:
    async def test_unauthenticated_gets_error(self):
        """Unauthenticated request gets error (dependency not overridden)."""
        # Clear overrides
        app.dependency_overrides.clear()
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            resp = await client.get("/api/v1/integrations")
        # Without auth, should get 401 or 403 (depends on middleware)
        assert resp.status_code in (401, 403, 422)
