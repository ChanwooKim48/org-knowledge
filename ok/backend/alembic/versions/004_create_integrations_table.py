"""create integrations table

Revision ID: 004
Revises: 003
Create Date: 2026-03-23

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: str = "003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

integration_type_enum = sa.Enum(
    "slack", "google_drive", "email_google", "email_microsoft", "confluence",
    name="integration_type", create_type=True,
)
integration_status_enum = sa.Enum(
    "active", "disconnected", "error",
    name="integration_status", create_type=True,
)


def upgrade() -> None:
    # Create enum types
    integration_type_enum.create(op.get_bind(), checkfirst=True)
    integration_status_enum.create(op.get_bind(), checkfirst=True)

    # Create integrations table
    op.create_table(
        "integrations",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("org_id", sa.Text(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("integration_type", integration_type_enum, nullable=False),
        sa.Column("status", integration_status_enum, nullable=False, server_default="active"),
        sa.Column("config", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("oauth_access_token", sa.Text(), nullable=True),
        sa.Column("oauth_refresh_token", sa.Text(), nullable=True),
        sa.Column("token_expires_at", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )

    # Create indexes
    op.create_index("idx_integrations_org_id", "integrations", ["org_id"])
    op.create_index("idx_integrations_org_id_type", "integrations", ["org_id", "integration_type"])

    # Enable Row-Level Security
    op.execute("ALTER TABLE integrations ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY integrations_org_isolation ON integrations "
        "USING (org_id = current_setting('app.current_org_id'))"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS integrations_org_isolation ON integrations")
    op.execute("ALTER TABLE integrations DISABLE ROW LEVEL SECURITY")
    op.drop_index("idx_integrations_org_id_type", table_name="integrations")
    op.drop_index("idx_integrations_org_id", table_name="integrations")
    op.drop_table("integrations")
    integration_status_enum.drop(op.get_bind(), checkfirst=True)
    integration_type_enum.drop(op.get_bind(), checkfirst=True)
