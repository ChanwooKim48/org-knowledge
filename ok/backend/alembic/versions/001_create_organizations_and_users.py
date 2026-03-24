"""create organizations and users

Revision ID: 001
Revises:
Create Date: 2026-03-23

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

user_role_enum = sa.Enum("owner", "admin", "member", name="user_role", create_type=True)


def upgrade() -> None:
    # Create organizations table
    op.create_table(
        "organizations",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("clerk_org_id", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("clerk_org_id"),
    )
    op.create_index("idx_organizations_clerk_org_id", "organizations", ["clerk_org_id"])

    # Create user_role enum type
    user_role_enum.create(op.get_bind(), checkfirst=True)

    # Create users table
    op.create_table(
        "users",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("clerk_user_id", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=True),
        sa.Column("role", user_role_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_users_organizations"),
        sa.UniqueConstraint("clerk_user_id"),
    )
    op.create_index("idx_users_org_id", "users", ["org_id"])
    op.create_index("idx_users_clerk_user_id", "users", ["clerk_user_id"])
    op.create_index("idx_users_email", "users", ["email"])

    # Enable Row-Level Security on users table
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY users_org_isolation ON users "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY users_org_isolation_insert ON users "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )


def downgrade() -> None:
    # Drop RLS policies and table
    op.execute("DROP POLICY IF EXISTS users_org_isolation_insert ON users")
    op.execute("DROP POLICY IF EXISTS users_org_isolation ON users")
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY")

    op.drop_index("idx_users_email", table_name="users")
    op.drop_index("idx_users_clerk_user_id", table_name="users")
    op.drop_index("idx_users_org_id", table_name="users")
    op.drop_table("users")

    user_role_enum.drop(op.get_bind(), checkfirst=True)

    op.drop_index("idx_organizations_clerk_org_id", table_name="organizations")
    op.drop_table("organizations")
