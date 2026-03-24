import pytest
from src.auth.dependencies import _ROLE_HIERARCHY, require_role
from src.core.dependencies import OrgContext


class TestRoleHierarchy:
    def test_owner_is_highest(self) -> None:
        assert _ROLE_HIERARCHY["owner"] > _ROLE_HIERARCHY["admin"]
        assert _ROLE_HIERARCHY["admin"] > _ROLE_HIERARCHY["member"]

    def test_all_roles_present(self) -> None:
        assert "owner" in _ROLE_HIERARCHY
        assert "admin" in _ROLE_HIERARCHY
        assert "member" in _ROLE_HIERARCHY


class TestRequireRole:
    @pytest.mark.asyncio
    async def test_owner_passes_owner_check(self) -> None:
        checker = require_role("owner")
        ctx = OrgContext(org_id="org1", user_id="u1", role="owner")
        result = await checker(org_context=ctx)
        assert result.role == "owner"

    @pytest.mark.asyncio
    async def test_admin_passes_admin_check(self) -> None:
        checker = require_role("admin")
        ctx = OrgContext(org_id="org1", user_id="u1", role="admin")
        result = await checker(org_context=ctx)
        assert result.role == "admin"

    @pytest.mark.asyncio
    async def test_owner_passes_admin_check(self) -> None:
        checker = require_role("admin")
        ctx = OrgContext(org_id="org1", user_id="u1", role="owner")
        result = await checker(org_context=ctx)
        assert result.role == "owner"

    @pytest.mark.asyncio
    async def test_member_fails_admin_check(self) -> None:
        from fastapi import HTTPException

        checker = require_role("admin")
        ctx = OrgContext(org_id="org1", user_id="u1", role="member")
        with pytest.raises(HTTPException) as exc_info:
            await checker(org_context=ctx)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_admin_fails_owner_check(self) -> None:
        from fastapi import HTTPException

        checker = require_role("owner")
        ctx = OrgContext(org_id="org1", user_id="u1", role="admin")
        with pytest.raises(HTTPException) as exc_info:
            await checker(org_context=ctx)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_member_passes_member_check(self) -> None:
        checker = require_role("member")
        ctx = OrgContext(org_id="org1", user_id="u1", role="member")
        result = await checker(org_context=ctx)
        assert result.role == "member"
