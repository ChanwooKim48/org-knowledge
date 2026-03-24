import structlog
from fastapi import APIRouter, Request, Response, status
from svix.webhooks import Webhook, WebhookVerificationError

from src.auth.service import cache_pending_user, create_organization, create_user_with_membership
from src.core.config import settings
from src.core.database import async_session
from src.users.service import handle_membership_deleted, handle_membership_updated

logger = structlog.get_logger()

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


@router.post("/clerk", status_code=status.HTTP_200_OK)
async def clerk_webhook(request: Request) -> Response:
    """Handle Clerk webhook events. Verified by Svix signature, not JWT."""
    body = await request.body()

    # Verify webhook signature
    if not settings.clerk_webhook_secret:
        logger.error("webhook_secret_missing")
        return Response(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    try:
        wh = Webhook(settings.clerk_webhook_secret)
        payload = wh.verify(
            body,
            {
                "svix-id": request.headers.get("svix-id", ""),
                "svix-timestamp": request.headers.get("svix-timestamp", ""),
                "svix-signature": request.headers.get("svix-signature", ""),
            },
        )
    except WebhookVerificationError:
        logger.warning("webhook_verification_failed")
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

    event_type = payload.get("type", "")
    data = payload.get("data", {})

    logger.info("webhook_received", event_type=event_type)

    if event_type == "user.created":
        await _handle_user_created(data)
    elif event_type == "organization.created":
        await _handle_organization_created(data)
    elif event_type == "organizationMembership.created":
        await _handle_membership_created(data)
    elif event_type == "organizationMembership.updated":
        await _handle_membership_updated(data)
    elif event_type == "organizationMembership.deleted":
        await _handle_membership_deleted(data)
    elif event_type == "organizationInvitation.accepted":
        # Invitation acceptance — user record created via organizationMembership.created
        logger.info("invitation_accepted", data=data)
    else:
        logger.info("webhook_event_ignored", event_type=event_type)

    return Response(status_code=status.HTTP_200_OK)


async def _handle_user_created(data: dict) -> None:  # type: ignore[type-arg]
    """Cache user info in Redis. Do NOT create DB record (no org_id yet)."""
    clerk_user_id = data.get("id", "")
    email_addresses = data.get("email_addresses", [])
    email = email_addresses[0].get("email_address", "") if email_addresses else ""
    first_name = data.get("first_name") or ""
    last_name = data.get("last_name") or ""
    display_name = f"{first_name} {last_name}".strip() or None

    await cache_pending_user(clerk_user_id, email, display_name)


async def _handle_organization_created(data: dict) -> None:  # type: ignore[type-arg]
    """Create Organization record in database."""
    clerk_org_id = data.get("id", "")
    name = data.get("name", "")

    if async_session is None:
        logger.error("database_not_configured")
        return

    async with async_session() as session:
        await create_organization(session, clerk_org_id, name)
        await session.commit()


async def _handle_membership_created(data: dict) -> None:  # type: ignore[type-arg]
    """Create User record when user joins an organization."""
    org_data = data.get("organization", {})
    clerk_org_id = org_data.get("id", "")
    public_user_data = data.get("public_user_data", {})
    clerk_user_id = public_user_data.get("user_id", "")
    clerk_role = data.get("role", "org:member")

    # Fallback email/name from membership payload
    email_fallback = public_user_data.get("identifier", "")
    first = public_user_data.get("first_name") or ""
    last = public_user_data.get("last_name") or ""
    display_name_fallback = f"{first} {last}".strip() or None

    if async_session is None:
        logger.error("database_not_configured")
        return

    async with async_session() as session:
        await create_user_with_membership(
            session,
            clerk_user_id=clerk_user_id,
            clerk_org_id=clerk_org_id,
            clerk_role=clerk_role,
            email_fallback=email_fallback,
            display_name_fallback=display_name_fallback,
        )
        await session.commit()


async def _handle_membership_updated(data: dict) -> None:  # type: ignore[type-arg]
    """Sync role changes from Clerk Dashboard."""
    org_data = data.get("organization", {})
    clerk_org_id = org_data.get("id", "")
    public_user_data = data.get("public_user_data", {})
    clerk_user_id = public_user_data.get("user_id", "")
    new_role = data.get("role", "org:member")

    if async_session is None:
        logger.error("database_not_configured")
        return

    async with async_session() as session:
        await handle_membership_updated(session, clerk_user_id, clerk_org_id, new_role)
        await session.commit()


async def _handle_membership_deleted(data: dict) -> None:  # type: ignore[type-arg]
    """Soft-delete user when removed from Clerk Dashboard."""
    org_data = data.get("organization", {})
    clerk_org_id = org_data.get("id", "")
    public_user_data = data.get("public_user_data", {})
    clerk_user_id = public_user_data.get("user_id", "")

    if async_session is None:
        logger.error("database_not_configured")
        return

    async with async_session() as session:
        await handle_membership_deleted(session, clerk_user_id, clerk_org_id)
        await session.commit()
