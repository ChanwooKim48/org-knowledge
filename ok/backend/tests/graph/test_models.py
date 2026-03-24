"""Tests for graph module SQLAlchemy models."""

from src.core.models import Base, OrgScopedBase
from src.graph.models import Entity, EntitySource, EntityType, Relationship


def test_entity_type_enum_values() -> None:
    """EntityType should have exactly four values."""
    values = [e.value for e in EntityType]
    assert values == ["person", "project", "decision", "event"]


def test_entity_inherits_org_scoped_base() -> None:
    """Entity should inherit from OrgScopedBase."""
    assert issubclass(Entity, OrgScopedBase)


def test_entity_tablename() -> None:
    """Entity table should be named 'entities'."""
    assert Entity.__tablename__ == "entities"


def test_entity_registered_in_metadata() -> None:
    """Entity table should be registered in Base metadata."""
    assert "entities" in Base.metadata.tables


def test_entity_has_required_columns() -> None:
    """Entity should have all required columns."""
    columns = {c.name for c in Entity.__table__.columns}
    expected = {
        "id", "org_id", "entity_type", "name", "description",
        "properties", "embedding", "confidence_score",
        "first_seen_at", "last_seen_at", "created_at", "updated_at",
    }
    assert expected.issubset(columns)


def test_entity_creates_with_cuid2() -> None:
    """Entity should auto-generate a CUID2 id on construction."""
    entity = Entity(org_id="test_org", entity_type=EntityType.person, name="Test Person")
    assert entity.id is not None
    assert isinstance(entity.id, str)
    assert len(entity.id) > 0


def test_entity_ids_are_unique() -> None:
    """Two Entity instances should have different auto-generated ids."""
    e1 = Entity(org_id="test_org", entity_type=EntityType.person, name="Person 1")
    e2 = Entity(org_id="test_org", entity_type=EntityType.project, name="Project 1")
    assert e1.id != e2.id


def test_relationship_inherits_org_scoped_base() -> None:
    """Relationship should inherit from OrgScopedBase."""
    assert issubclass(Relationship, OrgScopedBase)


def test_relationship_tablename() -> None:
    """Relationship table should be named 'relationships'."""
    assert Relationship.__tablename__ == "relationships"


def test_relationship_has_required_columns() -> None:
    """Relationship should have all required columns."""
    columns = {c.name for c in Relationship.__table__.columns}
    expected = {
        "id", "org_id", "source_entity_id", "target_entity_id",
        "relationship_type", "properties", "confidence_score",
        "created_at", "updated_at",
    }
    assert expected.issubset(columns)


def test_relationship_source_entity_fk() -> None:
    """Relationship source_entity_id should have FK to entities."""
    col = Relationship.__table__.c.source_entity_id
    fk_targets = [fk.target_fullname for fk in col.foreign_keys]
    assert "entities.id" in fk_targets


def test_relationship_target_entity_fk() -> None:
    """Relationship target_entity_id should have FK to entities."""
    col = Relationship.__table__.c.target_entity_id
    fk_targets = [fk.target_fullname for fk in col.foreign_keys]
    assert "entities.id" in fk_targets


def test_relationship_creates_with_cuid2() -> None:
    """Relationship should auto-generate a CUID2 id."""
    rel = Relationship(
        org_id="test_org",
        source_entity_id="src_id",
        target_entity_id="tgt_id",
        relationship_type="participated_in",
    )
    assert rel.id is not None
    assert isinstance(rel.id, str)


def test_entity_source_inherits_org_scoped_base() -> None:
    """EntitySource should inherit from OrgScopedBase."""
    assert issubclass(EntitySource, OrgScopedBase)


def test_entity_source_tablename() -> None:
    """EntitySource table should be named 'entity_sources'."""
    assert EntitySource.__tablename__ == "entity_sources"


def test_entity_source_has_required_columns() -> None:
    """EntitySource should have entity_id and ingestion_source_id FKs."""
    columns = {c.name for c in EntitySource.__table__.columns}
    expected = {"id", "org_id", "entity_id", "ingestion_source_id", "created_at", "updated_at"}
    assert expected.issubset(columns)


def test_entity_source_fks() -> None:
    """EntitySource should have FK references to entities and ingestion_sources."""
    entity_id_col = EntitySource.__table__.c.entity_id
    ingestion_source_id_col = EntitySource.__table__.c.ingestion_source_id
    assert any(fk.target_fullname == "entities.id" for fk in entity_id_col.foreign_keys)
    assert any(fk.target_fullname == "ingestion_sources.id" for fk in ingestion_source_id_col.foreign_keys)


def test_entities_table_has_indexes() -> None:
    """Entities table should have the composite index on org_id + entity_type."""
    index_names = {idx.name for idx in Entity.__table__.indexes}
    assert "idx_entities_org_id_entity_type" in index_names


def test_relationships_table_has_indexes() -> None:
    """Relationships table should have composite indexes on org_id + source/target."""
    index_names = {idx.name for idx in Relationship.__table__.indexes}
    assert "idx_relationships_org_id_source" in index_names
    assert "idx_relationships_org_id_target" in index_names
