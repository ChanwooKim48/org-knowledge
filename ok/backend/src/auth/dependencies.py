from collections.abc import Awaitable, Callable

from fastapi import Depends, HTTPException, status

from src.core.dependencies import OrgContext, get_org_context

# Role hierarchy: owner > admin > member
_ROLE_HIERARCHY: dict[str, int] = {
    "owner": 3,
    "admin": 2,
    "member": 1,
}


def require_role(minimum_role: str) -> Callable[..., Awaitable[OrgContext]]:
    """Create a FastAPI dependency that enforces minimum role level.

    Usage:
        @router.get("/admin-only")
        async def admin_endpoint(ctx: OrgContext = Depends(require_role("admin"))):
            ...
    """
    min_level = _ROLE_HIERARCHY.get(minimum_role, 0)

    async def _check_role(
        org_context: OrgContext = Depends(get_org_context),
    ) -> OrgContext:
        user_level = _ROLE_HIERARCHY.get(org_context.role, 0)
        if user_level < min_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {minimum_role} role or higher",
            )
        return org_context

    return _check_role
