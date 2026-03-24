import enum

from sqlalchemy import Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, OrgScopedBase, TimestampMixin, cuid_generator


class UserRole(enum.StrEnum):
    owner = "owner"
    admin = "admin"
    member = "member"


class UserStatus(enum.StrEnum):
    active = "active"
    invited = "invited"
    deactivated = "deactivated"


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    clerk_org_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False)

    __table_args__ = (Index("idx_organizations_clerk_org_id", "clerk_org_id"),)

    def __init__(self, **kwargs: object) -> None:
        if "id" not in kwargs:
            kwargs["id"] = cuid_generator()
        super().__init__(**kwargs)


class User(OrgScopedBase):
    __tablename__ = "users"

    clerk_user_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    role: Mapped[UserRole] = mapped_column(nullable=False)
    status: Mapped[UserStatus] = mapped_column(nullable=False, default=UserStatus.active, server_default="active")

    __table_args__ = (
        Index("idx_users_org_id", "org_id"),
        Index("idx_users_clerk_user_id", "clerk_user_id"),
        Index("idx_users_email", "email"),
    )
