import json
from unittest.mock import AsyncMock, patch

import pytest
from src.auth.models import UserRole
from src.auth.service import PENDING_USER_TTL, cache_pending_user


class TestCachePendingUser:
    @pytest.mark.asyncio
    async def test_caches_user_in_redis(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock()

        with patch("src.auth.service.get_redis_client", return_value=mock_redis):
            await cache_pending_user("user_123", "test@test.com", "Test User")

        mock_redis.set.assert_called_once()
        key = mock_redis.set.call_args[0][0]
        data = json.loads(mock_redis.set.call_args[0][1])
        assert key == "clerk:pending_user:user_123"
        assert data["email"] == "test@test.com"
        assert data["display_name"] == "Test User"
        assert mock_redis.set.call_args[1]["ex"] == PENDING_USER_TTL

    @pytest.mark.asyncio
    async def test_handles_no_redis_gracefully(self) -> None:
        with patch("src.auth.service.get_redis_client", return_value=None):
            # Should not raise
            await cache_pending_user("user_123", "test@test.com", None)

    @pytest.mark.asyncio
    async def test_caches_with_none_display_name(self) -> None:
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock()

        with patch("src.auth.service.get_redis_client", return_value=mock_redis):
            await cache_pending_user("user_123", "test@test.com", None)

        data = json.loads(mock_redis.set.call_args[0][1])
        assert data["display_name"] is None


class TestUserRoleEnum:
    def test_owner_role_exists(self) -> None:
        assert UserRole.owner.value == "owner"

    def test_admin_role_exists(self) -> None:
        assert UserRole.admin.value == "admin"

    def test_member_role_exists(self) -> None:
        assert UserRole.member.value == "member"
