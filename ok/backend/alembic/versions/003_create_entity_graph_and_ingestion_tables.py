"""create entity graph and ingestion tables

Revision ID: 003
Revises: 002
Create Date: 2026-03-23

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: str = "002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

entity_type_enum = sa.Enum("person", "project", "decision", "event", name="entity_type", create_type=True)
source_type_enum = sa.Enum("slack", "email", "google_drive", "confluence", "upload", name="source_type", create_type=True)


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Create entity_type enum
    entity_type_enum.create(op.get_bind(), checkfirst=True)

    # Create source_type enum
    source_type_enum.create(op.get_bind(), checkfirst=True)

    # --- entities table ---
    op.create_table(
        "entities",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("entity_type", entity_type_enum, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("properties", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("embedding", sa.Column("embedding", sa.Text()).type, nullable=True),  # placeholder, replaced below
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_entities_organizations"),
    )

    # Drop placeholder embedding column and add vector column via raw SQL
    op.drop_column("entities", "embedding")
    op.execute("ALTER TABLE entities ADD COLUMN embedding vector(1536)")

    op.create_index("idx_entities_org_id_entity_type", "entities", ["org_id", "entity_type"])

    # HNSW index for vector similarity search
    op.execute(
        "CREATE INDEX idx_entities_embedding_hnsw ON entities "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )

    # RLS for entities
    op.execute("ALTER TABLE entities ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY entities_org_isolation ON entities "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY entities_org_isolation_insert ON entities "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )

    # --- relationships table ---
    op.create_table(
        "relationships",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("source_entity_id", sa.Text(), nullable=False),
        sa.Column("target_entity_id", sa.Text(), nullable=False),
        sa.Column("relationship_type", sa.Text(), nullable=False),
        sa.Column("properties", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_relationships_organizations"),
        sa.ForeignKeyConstraint(["source_entity_id"], ["entities.id"], name="fk_relationships_source_entity"),
        sa.ForeignKeyConstraint(["target_entity_id"], ["entities.id"], name="fk_relationships_target_entity"),
    )
    op.create_index("idx_relationships_org_id_source", "relationships", ["org_id", "source_entity_id"])
    op.create_index("idx_relationships_org_id_target", "relationships", ["org_id", "target_entity_id"])

    # RLS for relationships
    op.execute("ALTER TABLE relationships ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY relationships_org_isolation ON relationships "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY relationships_org_isolation_insert ON relationships "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )

    # --- ingestion_sources table ---
    op.create_table(
        "ingestion_sources",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("source_type", source_type_enum, nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=True),
        sa.Column("raw_content", sa.Text(), nullable=True),
        sa.Column("processed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("metadata", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_ingestion_sources_organizations"),
    )
    op.create_index("idx_ingestion_sources_org_id_processed", "ingestion_sources", ["org_id", "processed"])

    # RLS for ingestion_sources
    op.execute("ALTER TABLE ingestion_sources ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY ingestion_sources_org_isolation ON ingestion_sources "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY ingestion_sources_org_isolation_insert ON ingestion_sources "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )

    # --- entity_sources junction table ---
    op.create_table(
        "entity_sources",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("org_id", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Text(), nullable=False),
        sa.Column("ingestion_source_id", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name="fk_entity_sources_organizations"),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name="fk_entity_sources_entities"),
        sa.ForeignKeyConstraint(
            ["ingestion_source_id"], ["ingestion_sources.id"], name="fk_entity_sources_ingestion_sources"
        ),
    )
    op.create_index("idx_entity_sources_entity_id", "entity_sources", ["entity_id"])
    op.create_index("idx_entity_sources_ingestion_source_id", "entity_sources", ["ingestion_source_id"])

    # RLS for entity_sources
    op.execute("ALTER TABLE entity_sources ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY entity_sources_org_isolation ON entity_sources "
        "USING (org_id = current_setting('app.current_org_id', true))"
    )
    op.execute(
        "CREATE POLICY entity_sources_org_isolation_insert ON entity_sources "
        "FOR INSERT WITH CHECK (org_id = current_setting('app.current_org_id', true))"
    )


def downgrade() -> None:
    # Drop entity_sources
    op.execute("DROP POLICY IF EXISTS entity_sources_org_isolation_insert ON entity_sources")
    op.execute("DROP POLICY IF EXISTS entity_sources_org_isolation ON entity_sources")
    op.execute("ALTER TABLE entity_sources DISABLE ROW LEVEL SECURITY")
    op.drop_index("idx_entity_sources_ingestion_source_id", table_name="entity_sources")
    op.drop_index("idx_entity_sources_entity_id", table_name="entity_sources")
    op.drop_table("entity_sources")

    # Drop ingestion_sources
    op.execute("DROP POLICY IF EXISTS ingestion_sources_org_isolation_insert ON ingestion_sources")
    op.execute("DROP POLICY IF EXISTS ingestion_sources_org_isolation ON ingestion_sources")
    op.execute("ALTER TABLE ingestion_sources DISABLE ROW LEVEL SECURITY")
    op.drop_index("idx_ingestion_sources_org_id_processed", table_name="ingestion_sources")
    op.drop_table("ingestion_sources")

    # Drop relationships
    op.execute("DROP POLICY IF EXISTS relationships_org_isolation_insert ON relationships")
    op.execute("DROP POLICY IF EXISTS relationships_org_isolation ON relationships")
    op.execute("ALTER TABLE relationships DISABLE ROW LEVEL SECURITY")
    op.drop_index("idx_relationships_org_id_target", table_name="relationships")
    op.drop_index("idx_relationships_org_id_source", table_name="relationships")
    op.drop_table("relationships")

    # Drop entities
    op.execute("DROP POLICY IF EXISTS entities_org_isolation_insert ON entities")
    op.execute("DROP POLICY IF EXISTS entities_org_isolation ON entities")
    op.execute("ALTER TABLE entities DISABLE ROW LEVEL SECURITY")
    op.execute("DROP INDEX IF EXISTS idx_entities_embedding_hnsw")
    op.drop_index("idx_entities_org_id_entity_type", table_name="entities")
    op.drop_table("entities")

    # Drop enum types
    source_type_enum.drop(op.get_bind(), checkfirst=True)
    entity_type_enum.drop(op.get_bind(), checkfirst=True)

    # Drop pgvector extension (optional — may be used by other schemas)
    # op.execute("DROP EXTENSION IF EXISTS vector")
