"""Tests for Google Drive integration API endpoints."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from src.core.dependencies import OrgContext, get_scoped_session
from src.integrations.dependencies import require_admin
from src.integrations.models import Integration, IntegrationStatus, IntegrationType
from src.main import app


def _mock_scoped_session():
    return AsyncMock()


def _make_org_context(role: str = "admin") -> OrgContext:
    return OrgContext(org_id="org_test123", user_id="user_test456", role=role)


def _make_mock_google_drive_integration(**kwargs) -> MagicMock:
    defaults = {
        "id": "int_gd_123",
        "integration_type": IntegrationType.google_drive,
        "status": IntegrationStatus.active,
        "config": {"folders": [{"id": "f1", "name": "Docs", "selected": True}], "available_folders_count": 1},
        "created_at": None,
        "updated_at": None,
        "oauth_access_token": "encrypted_token",
        "oauth_refresh_token": "encrypted_refresh",
        "token_expires_at": "2026-03-23T10:00:00+00:00",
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
    async def _require_admin_member():
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Admin or owner role required")

    app.dependency_overrides[require_admin] = _require_admin_member
    app.dependency_overrides[get_scoped_session] = _mock_scoped_session
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    app.dependency_overrides.pop(require_admin, None)
    app.dependency_overrides.pop(get_scoped_session, None)


class TestGoogleDriveConnect:
    async def test_returns_redirect_url(self, admin_client):
        """POST /integrations/google-drive/connect returns Google OAuth redirect URL."""
        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.initiate_google_drive_oauth = AsyncMock(
                return_value="https://accounts.google.com/o/oauth2/v2/auth?client_id=test"
            )
            resp = await admin_client.post("/api/v1/integrations/google-drive/connect")

        assert resp.status_code == 200
        data = resp.json()
        assert "redirect_url" in data
        assert "accounts.google.com" in data["redirect_url"]

    async def test_member_gets_403(self, member_client):
        """Non-admin users get 403 on Google Drive connect."""
        resp = await member_client.post("/api/v1/integrations/google-drive/connect")
        assert resp.status_code == 403


class TestGoogleDriveCallback:
    async def test_callback_creates_integration(self, admin_client):
        """GET /integrations/google-drive/callback creates integration and returns response."""
        mock_integration = _make_mock_google_drive_integration()

        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.complete_google_drive_oauth = AsyncMock(return_value=mock_integration)
            resp = await admin_client.get(
                "/api/v1/integrations/google-drive/callback",
                params={"code": "test_code", "state": "test_state"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "int_gd_123"
        assert data["integration_type"] == "google_drive"
        assert data["status"] == "active"
        # CRITICAL: No tokens in response
        assert "oauth_access_token" not in data
        assert "oauth_refresh_token" not in data

    async def test_callback_member_gets_403(self, member_client):
        """Non-admin users get 403 on Google Drive callback."""
        resp = await member_client.get(
            "/api/v1/integrations/google-drive/callback",
            params={"code": "test_code", "state": "test_state"},
        )
        assert resp.status_code == 403


class TestUpdateConfigWithFolders:
    async def test_updates_folder_config(self, admin_client):
        """PUT /integrations/{id}/config with folder_ids calls update_folder_config."""
        mock_integration = _make_mock_google_drive_integration()

        with patch("src.integrations.router.IntegrationService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.update_folder_config = AsyncMock(return_value=mock_integration)
            resp = await admin_client.put(
                "/api/v1/integrations/int_gd_123/config",
                json={"folder_ids": ["f1", "f2"]},
            )

        assert resp.status_code == 200
        instance.update_folder_config.assert_called_once()
