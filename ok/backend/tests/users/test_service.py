"""Tests for UserService business logic."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from src.auth.models import UserRole, UserStatus
from src.core.dependencies import OrgContext
from src.users.exceptions import ClerkAPIError, LastOwnerError
from src.users.service import UserService, handle_membership_deleted, handle_membership_updated


@pytest.fixture
def mock_session():
    """Create a mock async session."""
    session = AsyncMock()
    return session


@pytest.fixture
def admin_context():
    return OrgContext(org_id="org_123", user_id="user_456", role="admin")


@pytest.fixture
def service(mock_session, admin_context):
    return UserService(session=mock_session, org_context=admin_context)


# --- invite_user tests ---


async def test_invite_user_calls_clerk_api(service, mock_session):
    """invite_user should call Clerk API with correct parameters."""
    # Mock DB lookups: _get_clerk_org_id returns clerk_org, _get_user_clerk_id returns clerk_user
    org_result = MagicMock()
    org_result.scalar_one_or_none.return_value = "clerk_org_abc"
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = "clerk_user_456"
    mock_session.execute.side_effect = [org_result, MagicMock(), user_result]

    mock_response = MagicMock()
    mock_response.json.return_value = {
        "id": "inv_123",
        "email_address": "test@example.com",
        "role": "org:member",
        "status": "pending",
        "created_at": 1234567890,
    }
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response

    with patch("src.users.service.httpx.AsyncClient") as mock_async_client:
        mock_async_client.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_async_client.return_value.__aexit__ = AsyncMock(return_value=False)

        result = await service.invite_user("test@example.com", "org:member")

    assert result["id"] == "inv_123"
    assert result["status"] == "pending"


async def test_invite_user_clerk_api_failure(service, mock_session):
    """invite_user should raise ClerkAPIError on Clerk API failure."""
    org_result = MagicMock()
    org_result.scalar_one_or_none.return_value = "clerk_org_abc"
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = "clerk_user_456"
    mock_session.execute.side_effect = [org_result, MagicMock(), user_result]

    mock_response = MagicMock()
    mock_response.status_code = 422
    mock_response.text = "Invalid email"
    mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "error", request=MagicMock(), response=mock_response
    )

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response

    with patch("src.users.service.httpx.AsyncClient") as mock_async_client:
        mock_async_client.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_async_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(ClerkAPIError):
            await service.invite_user("bad@example.com", "org:member")


# --- list_users tests ---


async def test_list_users_returns_paginated(service, mock_session):
    """list_users should return users and total count."""
    mock_user = MagicMock()
    mock_user.id = "u1"

    count_result = MagicMock()
    count_result.scalar_one.return_value = 1

    users_result = MagicMock()
    users_result.scalars.return_value.all.return_value = [mock_user]

    # execute calls: SET RLS, count, fetch
    mock_session.execute.side_effect = [MagicMock(), count_result, users_result]

    users, total = await service.list_users(page=1, page_size=20)

    assert total == 1
    assert len(users) == 1


# --- update_user_role tests ---


async def test_update_role_prevents_last_owner_demotion(service, mock_session):
    """Cannot demote the last owner."""
    mock_user = MagicMock()
    mock_user.role = UserRole.owner
    mock_user.id = "u1"
    mock_user.clerk_user_id = "clerk_u1"
    mock_user.org_id = "org_123"

    # SET RLS, then get_user
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = mock_user

    # owner count
    count_result = MagicMock()
    count_result.scalar_one.return_value = 1

    mock_session.execute.side_effect = [MagicMock(), user_result, count_result]

    with pytest.raises(LastOwnerError):
        await service.update_user_role("u1", "admin")


# --- remove_user tests ---


async def test_remove_user_prevents_last_owner_removal(service, mock_session):
    """Cannot remove the last owner."""
    mock_user = MagicMock()
    mock_user.role = UserRole.owner
    mock_user.id = "u1"
    mock_user.org_id = "org_123"

    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = mock_user

    count_result = MagicMock()
    count_result.scalar_one.return_value = 1

    mock_session.execute.side_effect = [MagicMock(), user_result, count_result]

    with pytest.raises(LastOwnerError):
        await service.remove_user("u1")


# --- Webhook handler tests ---


async def test_handle_membership_updated_syncs_role(mock_session):
    """Membership update webhook should sync role to DB."""
    mock_org = MagicMock()
    mock_org.id = "org_123"

    mock_user = MagicMock()
    mock_user.role = UserRole.member

    org_result = MagicMock()
    org_result.scalar_one_or_none.return_value = mock_org

    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = mock_user

    mock_session.execute.side_effect = [org_result, MagicMock(), user_result]

    await handle_membership_updated(mock_session, "clerk_u1", "clerk_org_1", "org:admin")

    assert mock_user.role == UserRole.admin


async def test_handle_membership_deleted_deactivates_user(mock_session):
    """Membership delete webhook should soft-delete user."""
    mock_org = MagicMock()
    mock_org.id = "org_123"

    mock_user = MagicMock()
    mock_user.status = UserStatus.active

    org_result = MagicMock()
    org_result.scalar_one_or_none.return_value = mock_org

    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = mock_user

    mock_session.execute.side_effect = [org_result, MagicMock(), user_result]

    await handle_membership_deleted(mock_session, "clerk_u1", "clerk_org_1")

    assert mock_user.status == UserStatus.deactivated


async def test_handle_membership_updated_org_not_found(mock_session):
    """Webhook should gracefully handle missing org."""
    org_result = MagicMock()
    org_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = org_result

    await handle_membership_updated(mock_session, "clerk_u1", "clerk_org_missing", "org:admin")


async def test_handle_membership_deleted_user_not_found(mock_session):
    """Webhook should gracefully handle missing user."""
    mock_org = MagicMock()
    mock_org.id = "org_123"

    org_result = MagicMock()
    org_result.scalar_one_or_none.return_value = mock_org

    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = None

    mock_session.execute.side_effect = [org_result, MagicMock(), user_result]

    await handle_membership_deleted(mock_session, "clerk_u1", "clerk_org_1")
