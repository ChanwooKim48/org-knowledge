"""add share_token to narrative_responses and history index to queries

Revision ID: 008
Revises: 007
Create Date: 2026-03-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "008"
down_revision: str = "007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("narrative_responses", sa.Column("share_token", sa.Text(), nullable=True))
    op.create_unique_constraint(
        "uq_narrative_responses_share_token", "narrative_responses", ["share_token"]
    )
    op.create_index(
        "idx_queries_org_thread_created",
        "queries",
        ["org_id", "thread_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_queries_org_thread_created", table_name="queries")
    op.drop_constraint("uq_narrative_responses_share_token", "narrative_responses", type_="unique")
    op.drop_column("narrative_responses", "share_token")
