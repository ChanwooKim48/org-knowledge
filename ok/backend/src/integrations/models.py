"""SQLAlchemy ORM models for the integrations module."""

from __future__ import annotations

import enum

from sqlalchemy import Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import OrgScopedBase


class IntegrationType(enum.StrEnum):
    slack = "slack"
    google_drive = "google_drive"
    email_google = "email_google"
    email_microsoft = "email_microsoft"
    confluence = "confluence"


class IntegrationStatus(enum.StrEnum):
    active = "active"
    disconnected = "disconnected"
    error = "error"


class Integration(OrgScopedBase):
    __tablename__ = "integrations"

    integration_type: Mapped[IntegrationType] = mapped_column(nullable=False)
    status: Mapped[IntegrationStatus] = mapped_column(
        nullable=False, default=IntegrationStatus.active, server_default="active"
    )
    config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # type: ignore[type-arg]
    oauth_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    oauth_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_integrations_org_id", "org_id"),
        Index("idx_integrations_org_id_type", "org_id", "integration_type"),
    )
