from datetime import datetime

from pydantic import BaseModel, EmailStr


class InviteUserRequest(BaseModel):
    email_address: EmailStr
    role: str = "org:member"  # Clerk role format


class UpdateUserRoleRequest(BaseModel):
    role: str  # Internal role: "admin" or "member"


class UserResponse(BaseModel):
    id: str
    org_id: str
    email: str
    display_name: str | None
    role: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int


class InvitationResponse(BaseModel):
    id: str
    email_address: str
    role: str
    status: str
    created_at: int  # Clerk returns unix timestamp


class InvitationListResponse(BaseModel):
    items: list[InvitationResponse]
    total: int


class PaginationParams(BaseModel):
    page: int = 1
    page_size: int = 20
