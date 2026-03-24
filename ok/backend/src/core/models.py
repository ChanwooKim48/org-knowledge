from datetime import datetime

from cuid2 import cuid_wrapper
from sqlalchemy import ForeignKey, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

cuid_generator = cuid_wrapper()


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )


class OrgScopedBase(Base, TimestampMixin):
    __abstract__ = True

    id: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )
    org_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    def __init__(self, **kwargs: object) -> None:
        if "id" not in kwargs:
            kwargs["id"] = cuid_generator()
        super().__init__(**kwargs)
