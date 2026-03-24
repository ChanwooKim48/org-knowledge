"""add user status column

Revision ID: 002
Revises: 001
Create Date: 2026-03-23

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: str | None = "001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

user_status_enum = sa.Enum("active", "invited", "deactivated", name="user_status", create_type=True)


def upgrade() -> None:
    user_status_enum.create(op.get_bind(), checkfirst=True)
    op.add_column("users", sa.Column("status", user_status_enum, nullable=False, server_default="active"))


def downgrade() -> None:
    op.drop_column("users", "status")
    user_status_enum.drop(op.get_bind(), checkfirst=True)
