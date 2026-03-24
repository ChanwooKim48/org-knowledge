import httpx
import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Organization, User, UserRole, UserStatus
from src.core.config import settings
from src.core.dependencies import OrgContext
from src.users.exceptions import ClerkAPIError, LastOwnerError, UserNotFoundError

logger = structlog.get_logger()

CLERK_API_BASE = "https://api.clerk.com/v1"


def _clerk_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.clerk_secret_key}"}


class UserService:
    def __init__(self, session: AsyncSession, org_context: OrgContext) -> None:
        self.session = session
        self.org_context = org_context

    async def _get_clerk_org_id(self) -> str:
        """Look up Clerk org ID from internal org ID."""
        result = await self.session.execute(
            select(Organization.clerk_org_id).where(Organization.id == self.org_context.org_id)
        )
        clerk_org_id = result.scalar_one_or_none()
        if clerk_org_id is None:
            raise ClerkAPIError("Organization not found")
        return clerk_org_id

    async def _get_user_clerk_id(self, user_id: str) -> str:
        """Look up Clerk user ID from internal user ID."""
        await self.session.execute(
            text("SET app.current_org_id = :org_id"), {"org_id": self.org_context.org_id}
        )
        result = await self.session.execute(
            select(User.clerk_user_id).where(User.id == user_id, User.org_id == self.org_context.org_id)
        )
        clerk_user_id = result.scalar_one_or_none()
        if clerk_user_id is None:
            raise UserNotFoundError()
        return clerk_user_id

    # --- Invitation ---

    async def invite_user(self, email_address: str, role: str) -> dict:
        """Send an organization invitation via Clerk Backend API."""

        clerk_org_id = await self._get_clerk_org_id()

        # Get the inviter's clerk_user_id
        inviter_clerk_id = await self._get_user_clerk_id(self.org_context.user_id)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{CLERK_API_BASE}/organizations/{clerk_org_id}/invitations",
                    headers=_clerk_headers(),
                    json={
                        "inviter_user_id": inviter_clerk_id,
                        "email_address": email_address,
                        "role": role,
                        "redirect_url": f"{settings.frontend_url}/sign-up",
                    },
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error("clerk_invite_failed", status_code=e.response.status_code, detail=e.response.text)
            raise ClerkAPIError(f"Failed to send invitation: {e.response.text}")

    async def list_invitations(self, clerk_org_id: str | None = None) -> dict:
        """List pending invitations from Clerk Backend API."""

        if clerk_org_id is None:
            clerk_org_id = await self._get_clerk_org_id()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{CLERK_API_BASE}/organizations/{clerk_org_id}/invitations",
                    headers=_clerk_headers(),
                    params={"status": "pending"},
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error("clerk_list_invitations_failed", status_code=e.response.status_code)
            raise ClerkAPIError(f"Failed to list invitations: {e.response.text}")

    async def revoke_invitation(self, invitation_id: str) -> dict:
        """Revoke a pending invitation via Clerk Backend API."""

        clerk_org_id = await self._get_clerk_org_id()
        requester_clerk_id = await self._get_user_clerk_id(self.org_context.user_id)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{CLERK_API_BASE}/organizations/{clerk_org_id}/invitations/{invitation_id}/revoke",
                    headers=_clerk_headers(),
                    json={"requesting_user_id": requester_clerk_id},
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error("clerk_revoke_invitation_failed", status_code=e.response.status_code)
            raise ClerkAPIError(f"Failed to revoke invitation: {e.response.text}")

    # --- User listing ---

    async def list_users(self, page: int = 1, page_size: int = 20) -> tuple[list[User], int]:
        """List users in the organization (paginated)."""
        await self.session.execute(
            text("SET app.current_org_id = :org_id"), {"org_id": self.org_context.org_id}
        )

        # Count total
        count_result = await self.session.execute(
            select(func.count(User.id)).where(
                User.org_id == self.org_context.org_id,
                User.status != UserStatus.deactivated,
            )
        )
        total = count_result.scalar_one()

        # Fetch page
        offset = (page - 1) * page_size
        result = await self.session.execute(
            select(User)
            .where(User.org_id == self.org_context.org_id, User.status != UserStatus.deactivated)
            .order_by(User.created_at)
            .offset(offset)
            .limit(page_size)
        )
        users = list(result.scalars().all())

        return users, total

    async def get_user(self, user_id: str) -> User:
        """Get a single user by ID."""
        await self.session.execute(
            text("SET app.current_org_id = :org_id"), {"org_id": self.org_context.org_id}
        )
        result = await self.session.execute(
            select(User).where(User.id == user_id, User.org_id == self.org_context.org_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise UserNotFoundError()
        return user

    # --- Role management ---

    async def update_user_role(self, user_id: str, new_role: str) -> User:
        """Update a user's role in both Clerk and local DB."""

        user = await self.get_user(user_id)

        # Prevent demotion of last owner
        if user.role == UserRole.owner and new_role != "owner":
            await self._check_not_last_owner("demote")

        clerk_org_id = await self._get_clerk_org_id()

        # Map internal role to Clerk role
        clerk_role = "org:admin" if new_role in ("owner", "admin") else "org:member"

        # Update in Clerk via Backend API
        try:
            async with httpx.AsyncClient() as client:
                # List memberships to find the membership_id
                members_resp = await client.get(
                    f"{CLERK_API_BASE}/organizations/{clerk_org_id}/memberships",
                    headers=_clerk_headers(),
                    params={"user_id": user.clerk_user_id},
                )
                members_resp.raise_for_status()
                members_data = members_resp.json()

                membership = None
                for m in members_data.get("data", []):
                    if m.get("public_user_data", {}).get("user_id") == user.clerk_user_id:
                        membership = m
                        break

                if membership is None:
                    raise ClerkAPIError("Membership not found in Clerk")

                # Update membership role
                update_resp = await client.patch(
                    f"{CLERK_API_BASE}/organizations/{clerk_org_id}/memberships/{membership['id']}",
                    headers=_clerk_headers(),
                    json={"role": clerk_role},
                )
                update_resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error("clerk_update_role_failed", status_code=e.response.status_code)
            raise ClerkAPIError(f"Failed to update role in Clerk: {e.response.text}")

        # Update local DB
        user.role = UserRole(new_role)
        await self.session.flush()

        logger.info("user_role_updated", user_id=user_id, new_role=new_role)
        return user

    # --- User removal ---

    async def remove_user(self, user_id: str) -> User:
        """Remove a user from the organization (soft delete + Clerk removal)."""

        user = await self.get_user(user_id)

        # Prevent removal of last owner
        if user.role == UserRole.owner:
            await self._check_not_last_owner("remove")

        clerk_org_id = await self._get_clerk_org_id()

        # Remove from Clerk organization
        try:
            async with httpx.AsyncClient() as client:
                response = await client.delete(
                    f"{CLERK_API_BASE}/organizations/{clerk_org_id}/memberships/{user.clerk_user_id}",
                    headers=_clerk_headers(),
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error("clerk_remove_user_failed", status_code=e.response.status_code)
            raise ClerkAPIError(f"Failed to remove user from Clerk: {e.response.text}")

        # Soft delete in local DB
        user.status = UserStatus.deactivated
        await self.session.flush()

        logger.info("user_removed", user_id=user_id)
        return user

    # --- Helpers ---

    async def _check_not_last_owner(self, action: str) -> None:
        """Raise if this would remove the last owner."""
        owner_count = await self.session.execute(
            select(func.count(User.id)).where(
                User.org_id == self.org_context.org_id,
                User.role == UserRole.owner,
                User.status == UserStatus.active,
            )
        )
        count = owner_count.scalar_one()
        if count <= 1:
            raise LastOwnerError(action)


# --- Standalone functions for webhook handlers ---


async def handle_membership_updated(
    session: AsyncSession, clerk_user_id: str, clerk_org_id: str, new_clerk_role: str
) -> None:
    """Sync role change from Clerk webhook."""
    org_result = await session.execute(
        select(Organization).where(Organization.clerk_org_id == clerk_org_id)
    )
    org = org_result.scalar_one_or_none()
    if org is None:
        logger.warning("webhook_org_not_found", clerk_org_id=clerk_org_id)
        return

    await session.execute(text("SET app.current_org_id = :org_id"), {"org_id": org.id})

    user_result = await session.execute(
        select(User).where(User.clerk_user_id == clerk_user_id, User.org_id == org.id)
    )
    user = user_result.scalar_one_or_none()
    if user is None:
        logger.warning("webhook_user_not_found", clerk_user_id=clerk_user_id)
        return

    # Map Clerk role to internal role
    if new_clerk_role == "org:admin":
        user.role = UserRole.admin
    else:
        user.role = UserRole.member

    await session.flush()
    logger.info("user_role_synced", clerk_user_id=clerk_user_id, new_role=user.role.value)


async def handle_membership_deleted(session: AsyncSession, clerk_user_id: str, clerk_org_id: str) -> None:
    """Soft-delete user when membership is removed via Clerk."""
    org_result = await session.execute(
        select(Organization).where(Organization.clerk_org_id == clerk_org_id)
    )
    org = org_result.scalar_one_or_none()
    if org is None:
        logger.warning("webhook_org_not_found", clerk_org_id=clerk_org_id)
        return

    await session.execute(text("SET app.current_org_id = :org_id"), {"org_id": org.id})

    user_result = await session.execute(
        select(User).where(User.clerk_user_id == clerk_user_id, User.org_id == org.id)
    )
    user = user_result.scalar_one_or_none()
    if user is None:
        logger.warning("webhook_user_not_found", clerk_user_id=clerk_user_id)
        return

    user.status = UserStatus.deactivated
    await session.flush()
    logger.info("user_deactivated_via_webhook", clerk_user_id=clerk_user_id)
