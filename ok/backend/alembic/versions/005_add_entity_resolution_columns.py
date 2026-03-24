"""add entity resolution columns and pending_resolutions table

Revision ID: 005
Revises: 004
Create Date: 2026-03-23

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: str = "004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Add merged_into_id to entities table ---
    op.add_column("entities", sa.Column("merged_into_id", sa.Text(), nullable=True))
    op.create_foreign_key(
        "fk_entities_merged_into",
        "entities",
        "entities",
        ["merged_into_id"],
        ["id"],
    )
    op.create_index("idx_entities_merged_into_id", "entities", ["merged_into_id"])

    # Functional index for case-insensitive name matching
    op.execute("CREATE INDEX idx_entities_org_id_name_lower ON entities (org_id, lower(name))")

    # --- Create pending_resolutions table ---
    op.create_table(
        "pending_resolutions",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("entity_a_id", sa.Text(), nullable=False),
        sa.Column("entity_b_id", sa.Text(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("status", sa.Text(), server_default="pending", nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name="fk_pending_resolutions_organizations",
        ),
        sa.ForeignKeyConstraint(
            ["entity_a_id"],
            ["entities.id"],
            name="fk_pending_resolutions_entity_a",
        ),
        sa.ForeignKeyConstraint(
            ["entity_b_id"],
            ["entities.id"],
            name="fk_pending_resolutions_entity_b",
        ),
        sa.UniqueConstraint(
            "org_id",
            "entity_a_id",
            "entity_b_id",
            name="uq_pending_resolutions_org_pair",
        ),
    )

    # RLS for pending_resolutions
    op.execute("ALTER TABLE pending_resolutions ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY pending_resolutions_org_isolation ON pending_resolutions "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY pending_resolutions_org_isolation_insert ON pending_resolutions "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )


def downgrade() -> None:
    # Drop pending_resolutions
    op.execute("DROP POLICY IF EXISTS pending_resolutions_org_isolation_insert ON pending_resolutions")
    op.execute("DROP POLICY IF EXISTS pending_resolutions_org_isolation ON pending_resolutions")
    op.execute("ALTER TABLE pending_resolutions DISABLE ROW LEVEL SECURITY")
    op.drop_table("pending_resolutions")

    # Drop entities additions
    op.execute("DROP INDEX IF EXISTS idx_entities_org_id_name_lower")
    op.drop_index("idx_entities_merged_into_id", table_name="entities")
    op.drop_constraint("fk_entities_merged_into", "entities", type_="foreignkey")
    op.drop_column("entities", "merged_into_id")
