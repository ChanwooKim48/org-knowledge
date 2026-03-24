from fastapi import APIRouter, Depends, Query

from src.auth.dependencies import require_role
from src.core.dependencies import OrgContext
from src.users.dependencies import get_user_service
from src.users.schemas import (
    InvitationListResponse,
    InvitationResponse,
    InviteUserRequest,
    UpdateUserRoleRequest,
    UserListResponse,
    UserResponse,
)
from src.users.service import UserService

router = APIRouter(prefix="/api/v1/organizations/{org_id}", tags=["users"])


# --- Invitation endpoints ---


@router.post("/invitations", status_code=201)
async def invite_user(
    org_id: str,
    request: InviteUserRequest,
    org_context: OrgContext = Depends(require_role("admin")),
    service: UserService = Depends(get_user_service),
) -> InvitationResponse:
    """Send an invitation to join the organization."""
    result = await service.invite_user(request.email_address, request.role)
    return InvitationResponse(
        id=result.get("id", ""),
        email_address=result.get("email_address", ""),
        role=result.get("role", ""),
        status=result.get("status", "pending"),
        created_at=result.get("created_at", 0),
    )


@router.get("/invitations")
async def list_invitations(
    org_id: str,
    org_context: OrgContext = Depends(require_role("admin")),
    service: UserService = Depends(get_user_service),
) -> InvitationListResponse:
    """List pending invitations for the organization."""
    result = await service.list_invitations()
    data = result.get("data", []) if isinstance(result, dict) else result
    items = [
        InvitationResponse(
            id=inv.get("id", ""),
            email_address=inv.get("email_address", ""),
            role=inv.get("role", ""),
            status=inv.get("status", ""),
            created_at=inv.get("created_at", 0),
        )
        for inv in data
    ]
    return InvitationListResponse(items=items, total=len(items))


@router.post("/invitations/{invitation_id}/revoke", status_code=200)
async def revoke_invitation(
    org_id: str,
    invitation_id: str,
    org_context: OrgContext = Depends(require_role("admin")),
    service: UserService = Depends(get_user_service),
) -> InvitationResponse:
    """Revoke a pending invitation."""
    result = await service.revoke_invitation(invitation_id)
    return InvitationResponse(
        id=result.get("id", ""),
        email_address=result.get("email_address", ""),
        role=result.get("role", ""),
        status=result.get("status", "revoked"),
        created_at=result.get("created_at", 0),
    )


# --- User endpoints ---


@router.get("/users")
async def list_users(
    org_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    org_context: OrgContext = Depends(require_role("member")),
    service: UserService = Depends(get_user_service),
) -> UserListResponse:
    """List users in the organization."""
    users, total = await service.list_users(page=page, page_size=page_size)
    return UserListResponse(
        items=[UserResponse.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/users/{user_id}/role")
async def update_user_role(
    org_id: str,
    user_id: str,
    request: UpdateUserRoleRequest,
    org_context: OrgContext = Depends(require_role("admin")),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    """Update a user's role."""
    user = await service.update_user_role(user_id, request.role)
    return UserResponse.model_validate(user)


@router.delete("/users/{user_id}", status_code=200)
async def remove_user(
    org_id: str,
    user_id: str,
    org_context: OrgContext = Depends(require_role("admin")),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    """Remove a user from the organization (soft delete)."""
    user = await service.remove_user(user_id)
    return UserResponse.model_validate(user)
