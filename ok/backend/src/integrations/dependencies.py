"""FastAPI dependency injection for the integrations module."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status

from src.core.dependencies import OrgContext, get_org_context


async def require_admin(
    org_context: OrgContext = Depends(get_org_context),
) -> OrgContext:
    """Require the authenticated user to be an admin or owner.

    Returns the OrgContext if authorized, raises 403 otherwise.
    """
    if org_context.role not in ("admin", "owner"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or owner role required for integration management",
        )
    return org_context
