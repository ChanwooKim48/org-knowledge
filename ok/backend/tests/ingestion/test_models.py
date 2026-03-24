"""Tests for ingestion module SQLAlchemy models."""

from src.core.models import Base, OrgScopedBase
from src.ingestion.models import IngestionSource, SourceType


def test_source_type_enum_values() -> None:
    """SourceType should have all expected values."""
    values = [e.value for e in SourceType]
    assert values == ["slack", "email", "email_google", "email_microsoft", "google_drive", "confluence", "upload"]


def test_ingestion_source_inherits_org_scoped_base() -> None:
    """IngestionSource should inherit from OrgScopedBase."""
    assert issubclass(IngestionSource, OrgScopedBase)


def test_ingestion_source_tablename() -> None:
    """IngestionSource table should be named 'ingestion_sources'."""
    assert IngestionSource.__tablename__ == "ingestion_sources"


def test_ingestion_source_registered_in_metadata() -> None:
    """IngestionSource table should be registered in Base metadata."""
    assert "ingestion_sources" in Base.metadata.tables


def test_ingestion_source_has_required_columns() -> None:
    """IngestionSource should have all required columns."""
    columns = {c.name for c in IngestionSource.__table__.columns}
    expected = {
        "id", "org_id", "source_type", "source_ref", "raw_content",
        "processed", "metadata", "created_at", "updated_at",
    }
    assert expected.issubset(columns)


def test_ingestion_source_creates_with_cuid2() -> None:
    """IngestionSource should auto-generate a CUID2 id."""
    source = IngestionSource(
        org_id="test_org",
        source_type=SourceType.slack,
        raw_content="test content",
    )
    assert source.id is not None
    assert isinstance(source.id, str)
    assert len(source.id) > 0


def test_ingestion_source_ids_are_unique() -> None:
    """Two IngestionSource instances should have different ids."""
    s1 = IngestionSource(org_id="test_org", source_type=SourceType.slack)
    s2 = IngestionSource(org_id="test_org", source_type=SourceType.email)
    assert s1.id != s2.id


def test_ingestion_source_processed_defaults_false() -> None:
    """IngestionSource processed field has server_default 'false' and Python default=False."""
    # The server_default ensures False at DB level; Python default is set via mapped_column
    col = IngestionSource.__table__.c.processed
    assert col.server_default is not None
    assert str(col.server_default.arg) == "false"
    # When explicitly passed, the value is honored
    source = IngestionSource(org_id="test_org", source_type=SourceType.upload, processed=False)
    assert source.processed is False


def test_ingestion_source_metadata_column_name() -> None:
    """IngestionSource metadata_ attribute should map to 'metadata' DB column."""
    col = IngestionSource.__table__.c.metadata
    assert col.name == "metadata"


def test_ingestion_sources_table_has_indexes() -> None:
    """IngestionSources table should have composite index on org_id + processed."""
    index_names = {idx.name for idx in IngestionSource.__table__.indexes}
    assert "idx_ingestion_sources_org_id_processed" in index_names
