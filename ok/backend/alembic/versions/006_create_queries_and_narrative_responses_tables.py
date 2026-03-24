"""create queries and narrative_responses tables

Revision ID: 006
Revises: 005
Create Date: 2026-03-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "006"
down_revision: str = "005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- queries table ---
    op.create_table(
        "queries",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Text(), nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_queries_organizations"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_queries_users"),
    )

    # Add vector column for query embedding via raw SQL (pgvector)
    op.execute("ALTER TABLE queries ADD COLUMN embedding vector(1536)")

    op.create_index("idx_queries_org_id", "queries", ["org_id"])
    op.create_index("idx_queries_org_id_user_id", "queries", ["org_id", "user_id"])
    op.create_index("idx_queries_org_id_created_at", "queries", ["org_id", "created_at"])

    # RLS for queries
    op.execute("ALTER TABLE queries ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY queries_org_isolation ON queries "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY queries_org_isolation_insert ON queries "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )

    # --- narrative_responses table ---
    op.create_table(
        "narrative_responses",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("query_id", sa.Text(), nullable=False),
        sa.Column("narrative_text", sa.Text(), nullable=False),
        sa.Column("sources", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("entities_referenced", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_narrative_responses_organizations"),
        sa.ForeignKeyConstraint(["query_id"], ["queries.id"], name="fk_narrative_responses_queries"),
    )

    op.create_index("idx_narrative_responses_org_id", "narrative_responses", ["org_id"])
    op.create_index("idx_narrative_responses_query_id", "narrative_responses", ["query_id"])

    # RLS for narrative_responses
    op.execute("ALTER TABLE narrative_responses ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY narrative_responses_org_isolation ON narrative_responses "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY narrative_responses_org_isolation_insert ON narrative_responses "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )


def downgrade() -> None:
    # Drop narrative_responses
    op.execute("DROP POLICY IF EXISTS narrative_responses_org_isolation_insert ON narrative_responses")
    op.execute("DROP POLICY IF EXISTS narrative_responses_org_isolation ON narrative_responses")
    op.execute("ALTER TABLE narrative_responses DISABLE ROW LEVEL SECURITY")
    op.drop_index("idx_narrative_responses_query_id", table_name="narrative_responses")
    op.drop_index("idx_narrative_responses_org_id", table_name="narrative_responses")
    op.drop_table("narrative_responses")

    # Drop queries
    op.execute("DROP POLICY IF EXISTS queries_org_isolation_insert ON queries")
    op.execute("DROP POLICY IF EXISTS queries_org_isolation ON queries")
    op.execute("ALTER TABLE queries DISABLE ROW LEVEL SECURITY")
    op.drop_index("idx_queries_org_id_created_at", table_name="queries")
    op.drop_index("idx_queries_org_id_user_id", table_name="queries")
    op.drop_index("idx_queries_org_id", table_name="queries")
    op.drop_table("queries")
