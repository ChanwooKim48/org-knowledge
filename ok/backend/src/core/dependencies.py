from collections.abc import AsyncGenerator
from dataclasses import dataclass

import structlog
from fastapi import Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Organization, User
from src.core.database import get_db_session
from src.core.security import ClerkJWTClaims, get_clerk_auth

logger = structlog.get_logger()


@dataclass
class OrgContext:
    org_id: str
    user_id: str
    role: str


async def _get_or_create_dev_context(session: AsyncSession, claims: ClerkJWTClaims) -> OrgContext:
    """In dev mode, auto-create org and user if they don't exist."""
    from src.core.config import settings

    org_result = await session.execute(
        select(Organization.id).where(Organization.clerk_org_id == claims.org_id)
    )
    org_id = org_result.scalar_one_or_none()

    if org_id is None:
        org = Organization(
            name="Dev Organization",
            clerk_org_id=claims.org_id,
        )
        session.add(org)
        await session.flush()
        org_id = org.id
        logger.info("dev_org_created", org_id=org_id)

    # Set RLS context before querying/inserting RLS-protected tables
    # Note: SET doesn't support parameterized queries in PostgreSQL, org_id is from our own DB
    await session.execute(text(f"SET app.current_org_id = '{org_id}'"))

    user_result = await session.execute(
        select(User).where(User.clerk_user_id == claims.sub, User.org_id == org_id)
    )
    user = user_result.scalar_one_or_none()

    if user is None:
        user = User(
            clerk_user_id=claims.sub,
            org_id=org_id,
            email="dev@localhost",
            display_name="Dev User",
            role="admin",
        )
        session.add(user)
        await session.flush()
        logger.info("dev_user_created", user_id=user.id)

    await session.commit()

    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    structlog.contextvars.bind_contextvars(org_id=org_id, user_id=user.id)
    return OrgContext(org_id=org_id, user_id=user.id, role=role)


async def get_org_context(
    claims: ClerkJWTClaims = Depends(get_clerk_auth),
    session: AsyncSession = Depends(get_db_session),
) -> OrgContext:
    """Extract org context from verified Clerk JWT claims.

    Maps Clerk external IDs to internal database IDs.
    In dev mode with fake claims, auto-creates org and user.
    """
    from src.core.config import settings

    if not claims.org_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No organization selected",
        )

    # Dev mode: auto-create org/user if needed
    if (
        settings.environment == "development"
        and not settings.clerk_issuer_url.startswith("https://")
    ):
        return await _get_or_create_dev_context(session, claims)

    # Look up internal organization by clerk_org_id
    org_result = await session.execute(select(Organization.id).where(Organization.clerk_org_id == claims.org_id))
    org_row = org_result.scalar_one_or_none()
    if org_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Organization not found",
        )
    internal_org_id = org_row

    # Look up internal user by clerk_user_id within this org
    user_result = await session.execute(
        select(User).where(
            User.clerk_user_id == claims.sub,
            User.org_id == internal_org_id,
        )
    )
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found in organization",
        )

    # Use role from database (authoritative) — not Clerk JWT role
    # This ensures owner role is correctly recognized (Clerk has no native "owner" concept)
    role = user.role.value if hasattr(user.role, "value") else str(user.role)

    structlog.contextvars.bind_contextvars(org_id=internal_org_id, user_id=user.id)

    return OrgContext(org_id=internal_org_id, user_id=user.id, role=role)


def _map_clerk_role(clerk_role: str | None) -> str:
    """Map Clerk organization role to internal role string."""
    if clerk_role == "org:admin":
        return "admin"
    return "member"


async def get_scoped_session(
    session: AsyncSession = Depends(get_db_session),
    org_context: OrgContext = Depends(get_org_context),
) -> AsyncGenerator[AsyncSession]:
    """Provide a session with RLS org_id context set."""
    # SET doesn't support parameterized queries in PostgreSQL; org_id is from our own DB
    await session.execute(text(f"SET app.current_org_id = '{org_context.org_id}'"))
    yield session
