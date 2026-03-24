"""Tests for email integration router endpoints."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from src.core.dependencies import OrgContext, get_scoped_session
from src.integrations.dependencies import require_admin
from src.integrations.models import IntegrationStatus, IntegrationType
from src.integrations.router import router


@pytest.fixture
def app():
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    # Override admin dependency
    async def mock_admin():
        return OrgContext(org_id="org_test", user_id="user_test", role="admin")

    # Override session dependency
    async def mock_session():
        return AsyncMock()

    app.dependency_overrides[require_admin] = mock_admin
    app.dependency_overrides[get_scoped_session] = mock_session
    return app


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


class TestEmailGoogleConnect:
    async def test_returns_redirect_url(self, client):
        with patch("src.integrations.router.IntegrationService") as mock_svc_cls:
            mock_svc = AsyncMock()
            mock_svc.initiate_email_google_oauth = AsyncMock(
                return_value="https://accounts.google.com/o/oauth2/v2/auth?test=1"
            )
            mock_svc_cls.return_value = mock_svc

            response = await client.post("/api/v1/integrations/email-google/connect")

        assert response.status_code == 200
        data = response.json()
        assert "accounts.google.com" in data["redirect_url"]


class TestEmailGoogleCallback:
    async def test_creates_integration(self, client):
        mock_integration = MagicMock()
        mock_integration.id = "int_123"
        mock_integration.integration_type = IntegrationType.email_google
        mock_integration.status = IntegrationStatus.active
        mock_integration.config = {}
        mock_integration.created_at = None
        mock_integration.updated_at = None

        with patch("src.integrations.router.IntegrationService") as mock_svc_cls:
            mock_svc = AsyncMock()
            mock_svc.complete_email_google_oauth = AsyncMock(return_value=mock_integration)
            mock_svc_cls.return_value = mock_svc

            response = await client.get(
                "/api/v1/integrations/email-google/callback",
                params={"code": "auth_code", "state": "state_token"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["integration_type"] == "email_google"


class TestEmailMicrosoftConnect:
    async def test_returns_redirect_url(self, client):
        with patch("src.integrations.router.IntegrationService") as mock_svc_cls:
            mock_svc = AsyncMock()
            mock_svc.initiate_email_microsoft_oauth = AsyncMock(
                return_value="https://login.microsoftonline.com/common/oauth2/v2.0/authorize?test=1"
            )
            mock_svc_cls.return_value = mock_svc

            response = await client.post("/api/v1/integrations/email-microsoft/connect")

        assert response.status_code == 200
        data = response.json()
        assert "login.microsoftonline.com" in data["redirect_url"]


class TestEmailMicrosoftCallback:
    async def test_creates_integration(self, client):
        mock_integration = MagicMock()
        mock_integration.id = "int_456"
        mock_integration.integration_type = IntegrationType.email_microsoft
        mock_integration.status = IntegrationStatus.active
        mock_integration.config = {}
        mock_integration.created_at = None
        mock_integration.updated_at = None

        with patch("src.integrations.router.IntegrationService") as mock_svc_cls:
            mock_svc = AsyncMock()
            mock_svc.complete_email_microsoft_oauth = AsyncMock(return_value=mock_integration)
            mock_svc_cls.return_value = mock_svc

            response = await client.get(
                "/api/v1/integrations/email-microsoft/callback",
                params={"code": "auth_code", "state": "state_token"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["integration_type"] == "email_microsoft"


class TestAdminRequired:
    async def test_non_admin_gets_403(self):
        """Non-admin users should get 403 on email integration endpoints."""
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")

        # Override with non-admin role - require_admin will reject
        from src.integrations.exceptions import IntegrationNotFoundError
        from src.integrations.router import integration_not_found_handler

        app.add_exception_handler(IntegrationNotFoundError, integration_not_found_handler)

        # Don't override require_admin — it should block non-admins
        # But for unit tests we simulate the 403 by making require_admin raise
        from fastapi import HTTPException

        async def mock_non_admin():
            raise HTTPException(status_code=403, detail="Admin required")

        async def mock_session():
            return AsyncMock()

        app.dependency_overrides[require_admin] = mock_non_admin
        app.dependency_overrides[get_scoped_session] = mock_session

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post("/api/v1/integrations/email-google/connect")
            assert resp.status_code == 403

            resp = await client.post("/api/v1/integrations/email-microsoft/connect")
            assert resp.status_code == 403
