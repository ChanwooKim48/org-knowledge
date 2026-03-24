"""add processing_status column to ingestion_sources

Revision ID: 009
Revises: 008
Create Date: 2026-03-24

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "009"
down_revision: str = "008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ingestion_sources",
        sa.Column("processing_status", sa.Text(), server_default="queued", nullable=False),
    )
    # Backfill existing rows: processed=true -> completed, else queued
    op.execute(
        "UPDATE ingestion_sources SET processing_status = 'completed' WHERE processed = true"
    )


def downgrade() -> None:
    op.drop_column("ingestion_sources", "processing_status")
