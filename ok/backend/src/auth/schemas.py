from pydantic import BaseModel


class WebhookEvent(BaseModel):
    type: str
    data: dict  # type: ignore[type-arg]
    object: str = "event"


class UserCreatedData(BaseModel):
    id: str  # Clerk user ID
    email_addresses: list[dict]  # type: ignore[type-arg]
    first_name: str | None = None
    last_name: str | None = None


class OrganizationCreatedData(BaseModel):
    id: str  # Clerk organization ID
    name: str
    slug: str | None = None


class OrganizationMembershipCreatedData(BaseModel):
    id: str  # Membership ID
    organization: dict  # type: ignore[type-arg]
    public_user_data: dict  # type: ignore[type-arg]
    role: str  # e.g. "org:admin", "org:member"
