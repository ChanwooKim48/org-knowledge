"""Tests for user management API endpoints."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from src.main import app


@pytest.fixture
def mock_user_service():
    """Create a mock UserService."""
    service = AsyncMock()
    return service


@pytest.fixture
def mock_org_context():
    """Create a mock OrgContext for admin user."""
    from src.core.dependencies import OrgContext

    return OrgContext(org_id="org_internal_123", user_id="user_internal_456", role="admin")


@pytest.fixture
def mock_org_context_member():
    """Create a mock OrgContext for member user."""
    from src.core.dependencies import OrgContext

    return OrgContext(org_id="org_internal_123", user_id="user_internal_456", role="member")


@pytest.fixture
def mock_org_context_owner():
    """Create a mock OrgContext for owner user."""
    from src.core.dependencies import OrgContext

    return OrgContext(org_id="org_internal_123", user_id="user_internal_456", role="owner")


def _override_deps(org_context, user_service):
    """Override FastAPI dependencies for testing."""
    from src.auth.dependencies import require_role
    from src.core.dependencies import get_org_context
    from src.users.dependencies import get_user_service

    app.dependency_overrides[get_org_context] = lambda: org_context
    app.dependency_overrides[get_user_service] = lambda: user_service

    # Override require_role to return a function that returns org_context
    def _mock_require_role(minimum_role: str):
        from fastapi import HTTPException, status
        from src.auth.dependencies import _ROLE_HIERARCHY

        min_level = _ROLE_HIERARCHY.get(minimum_role, 0)
        user_level = _ROLE_HIERARCHY.get(org_context.role, 0)

        async def _check():
            if user_level < min_level:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Requires {minimum_role} role or higher",
                )
            return org_context

        return _check

    app.dependency_overrides[require_role] = _mock_require_role


@pytest.fixture(autouse=True)
def cleanup_overrides():
    """Clean up dependency overrides after each test."""
    yield
    app.dependency_overrides.clear()


# --- Invitation endpoint tests ---


async def test_invite_user_as_admin(mock_org_context, mock_user_service):
    """Admin can invite a user."""
    mock_user_service.invite_user.return_value = {
        "id": "inv_123",
        "email_address": "new@example.com",
        "role": "org:member",
        "status": "pending",
        "created_at": 1234567890,
    }
    _override_deps(mock_org_context, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/organizations/org_internal_123/invitations",
            json={"email_address": "new@example.com", "role": "org:member"},
        )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == "inv_123"
    assert data["email_address"] == "new@example.com"
    assert data["status"] == "pending"
    mock_user_service.invite_user.assert_awaited_once_with("new@example.com", "org:member")


async def test_invite_user_as_owner(mock_org_context_owner, mock_user_service):
    """Owner can invite a user."""
    mock_user_service.invite_user.return_value = {
        "id": "inv_123",
        "email_address": "new@example.com",
        "role": "org:member",
        "status": "pending",
        "created_at": 1234567890,
    }
    _override_deps(mock_org_context_owner, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/organizations/org_internal_123/invitations",
            json={"email_address": "new@example.com"},
        )

    assert response.status_code == 201


async def test_invite_user_as_member_forbidden(mock_org_context_member, mock_user_service):
    """Member cannot invite users — 403 Forbidden."""
    _override_deps(mock_org_context_member, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/organizations/org_internal_123/invitations",
            json={"email_address": "new@example.com"},
        )

    assert response.status_code == 403


async def test_list_invitations_as_admin(mock_org_context, mock_user_service):
    """Admin can list pending invitations."""
    mock_user_service.list_invitations.return_value = {
        "data": [
            {
                "id": "inv_1",
                "email_address": "a@example.com",
                "role": "org:member",
                "status": "pending",
                "created_at": 1234567890,
            }
        ]
    }
    _override_deps(mock_org_context, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/organizations/org_internal_123/invitations")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["email_address"] == "a@example.com"


async def test_list_invitations_as_member_forbidden(mock_org_context_member, mock_user_service):
    """Member cannot list invitations."""
    _override_deps(mock_org_context_member, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/organizations/org_internal_123/invitations")

    assert response.status_code == 403


async def test_revoke_invitation_as_admin(mock_org_context, mock_user_service):
    """Admin can revoke an invitation."""
    mock_user_service.revoke_invitation.return_value = {
        "id": "inv_123",
        "email_address": "a@example.com",
        "role": "org:member",
        "status": "revoked",
        "created_at": 1234567890,
    }
    _override_deps(mock_org_context, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/organizations/org_internal_123/invitations/inv_123/revoke",
        )

    assert response.status_code == 200
    assert response.json()["status"] == "revoked"


# --- User listing endpoint tests ---


async def test_list_users_as_member(mock_org_context_member, mock_user_service):
    """Members can list users (read access)."""
    mock_user = MagicMock()
    mock_user.id = "u1"
    mock_user.org_id = "org_internal_123"
    mock_user.email = "user@example.com"
    mock_user.display_name = "Test User"
    mock_user.role = "member"
    mock_user.status = "active"
    mock_user.created_at = "2026-03-23T00:00:00"
    mock_user.updated_at = "2026-03-23T00:00:00"

    # Make model_validate work with mock
    mock_user_service.list_users.return_value = ([mock_user], 1)
    _override_deps(mock_org_context_member, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/organizations/org_internal_123/users")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1


# --- Role management endpoint tests ---


async def test_update_role_as_admin(mock_org_context, mock_user_service):
    """Admin can update a user's role."""
    mock_user = MagicMock()
    mock_user.id = "u1"
    mock_user.org_id = "org_internal_123"
    mock_user.email = "user@example.com"
    mock_user.display_name = "Test"
    mock_user.role = "admin"
    mock_user.status = "active"
    mock_user.created_at = "2026-03-23T00:00:00"
    mock_user.updated_at = "2026-03-23T00:00:00"

    mock_user_service.update_user_role.return_value = mock_user
    _override_deps(mock_org_context, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.patch(
            "/api/v1/organizations/org_internal_123/users/u1/role",
            json={"role": "admin"},
        )

    assert response.status_code == 200
    mock_user_service.update_user_role.assert_awaited_once_with("u1", "admin")


async def test_update_role_as_member_forbidden(mock_org_context_member, mock_user_service):
    """Member cannot update roles."""
    _override_deps(mock_org_context_member, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.patch(
            "/api/v1/organizations/org_internal_123/users/u1/role",
            json={"role": "admin"},
        )

    assert response.status_code == 403


# --- User removal endpoint tests ---


async def test_remove_user_as_admin(mock_org_context, mock_user_service):
    """Admin can remove a user."""
    mock_user = MagicMock()
    mock_user.id = "u1"
    mock_user.org_id = "org_internal_123"
    mock_user.email = "user@example.com"
    mock_user.display_name = "Test"
    mock_user.role = "member"
    mock_user.status = "deactivated"
    mock_user.created_at = "2026-03-23T00:00:00"
    mock_user.updated_at = "2026-03-23T00:00:00"

    mock_user_service.remove_user.return_value = mock_user
    _override_deps(mock_org_context, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.delete("/api/v1/organizations/org_internal_123/users/u1")

    assert response.status_code == 200
    assert response.json()["status"] == "deactivated"


async def test_remove_user_as_member_forbidden(mock_org_context_member, mock_user_service):
    """Member cannot remove users."""
    _override_deps(mock_org_context_member, mock_user_service)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.delete("/api/v1/organizations/org_internal_123/users/u1")

    assert response.status_code == 403
