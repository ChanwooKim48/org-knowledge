import json

import structlog
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Organization, User, UserRole
from src.core.redis import get_redis_client

logger = structlog.get_logger()

PENDING_USER_TTL = 86400  # 24 hours


async def cache_pending_user(clerk_user_id: str, email: str, display_name: str | None) -> None:
    """Cache user info in Redis until organizationMembership.created arrives."""
    redis = await get_redis_client()
    if redis is None:
        logger.warning("redis_unavailable", msg="Cannot cache pending user, Redis not configured")
        return

    data = json.dumps({"email": email, "display_name": display_name})
    await redis.set(f"clerk:pending_user:{clerk_user_id}", data, ex=PENDING_USER_TTL)
    logger.info("user_cached", clerk_user_id=clerk_user_id)


async def _get_cached_user(clerk_user_id: str) -> dict[str, str | None] | None:
    """Retrieve cached user info from Redis."""
    redis = await get_redis_client()
    if redis is None:
        return None

    data = await redis.get(f"clerk:pending_user:{clerk_user_id}")
    if data is None:
        return None

    return json.loads(data)  # type: ignore[no-any-return]


async def create_organization(session: AsyncSession, clerk_org_id: str, name: str) -> Organization | None:
    """Create an Organization record. Returns None if already exists (idempotent)."""
    org = Organization(clerk_org_id=clerk_org_id, name=name)
    session.add(org)
    try:
        await session.flush()
        logger.info("organization_created", clerk_org_id=clerk_org_id, org_id=org.id)
        return org
    except IntegrityError:
        await session.rollback()
        logger.info("organization_already_exists", clerk_org_id=clerk_org_id)
        # Fetch existing org for return
        result = await session.execute(select(Organization).where(Organization.clerk_org_id == clerk_org_id))
        return result.scalar_one_or_none()


async def create_user_with_membership(
    session: AsyncSession,
    clerk_user_id: str,
    clerk_org_id: str,
    clerk_role: str,
    email_fallback: str | None = None,
    display_name_fallback: str | None = None,
) -> User | None:
    """Create a User record when organizationMembership.created fires.

    Looks up cached user info from Redis, falls back to provided data.
    Returns None if user already exists (idempotent).
    """
    # Look up internal org_id
    org_result = await session.execute(select(Organization).where(Organization.clerk_org_id == clerk_org_id))
    org = org_result.scalar_one_or_none()
    if org is None:
        logger.error("org_not_found_for_membership", clerk_org_id=clerk_org_id)
        return None

    # Get user info from Redis cache or fallback
    cached = await _get_cached_user(clerk_user_id)
    email = (cached or {}).get("email") or email_fallback or ""
    display_name = (cached or {}).get("display_name") or display_name_fallback

    # Determine role: check if this is the first member of the org
    existing_members = await session.execute(select(User.id).where(User.org_id == org.id).limit(1))
    is_first_member = existing_members.scalar_one_or_none() is None

    if is_first_member:
        role = UserRole.owner
    elif clerk_role == "org:admin":
        role = UserRole.admin
    else:
        role = UserRole.member

    # Set RLS context for users table
    await session.execute(text("SET app.current_org_id = :org_id"), {"org_id": org.id})

    user = User(
        clerk_user_id=clerk_user_id,
        org_id=org.id,
        email=email,
        display_name=display_name,
        role=role,
    )
    session.add(user)
    try:
        await session.flush()
        logger.info(
            "user_created",
            clerk_user_id=clerk_user_id,
            org_id=org.id,
            role=role.value,
            is_first_member=is_first_member,
        )
        return user
    except IntegrityError:
        await session.rollback()
        logger.info("user_already_exists", clerk_user_id=clerk_user_id)
        return None
