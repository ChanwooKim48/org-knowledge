"""add thread_id and response_mode to queries

Revision ID: 007
Revises: 006
Create Date: 2026-03-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "007"
down_revision: str = "006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add thread_id column (nullable FK to queries.id for conversation threading)
    op.add_column(
        "queries",
        sa.Column("thread_id", sa.Text(), nullable=True),
    )
    op.create_foreign_key(
        "fk_queries_thread_id",
        "queries",
        "queries",
        ["thread_id"],
        ["id"],
    )
    op.create_index("idx_queries_thread_id", "queries", ["thread_id"])

    # Add response_mode column (quick/standard/deep)
    op.add_column(
        "queries",
        sa.Column(
            "response_mode",
            sa.Text(),
            nullable=False,
            server_default="standard",
        ),
    )

    # Add composite index for efficient thread history queries
    op.create_index(
        "idx_queries_org_thread_created",
        "queries",
        ["org_id", "thread_id", "created_at"],
    )

    # Verify relationship indexes exist for adaptive traversal
    # These may already exist from migration 003; create only if missing
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_relationships_source_org "
        "ON relationships(source_entity_id, org_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_relationships_target_org "
        "ON relationships(target_entity_id, org_id)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_relationships_target_org")
    op.execute("DROP INDEX IF EXISTS idx_relationships_source_org")
    op.drop_index("idx_queries_org_thread_created", table_name="queries")
    op.drop_constraint("fk_queries_thread_id", "queries", type_="foreignkey")
    op.drop_index("idx_queries_thread_id", table_name="queries")
    op.drop_column("queries", "response_mode")
    op.drop_column("queries", "thread_id")
