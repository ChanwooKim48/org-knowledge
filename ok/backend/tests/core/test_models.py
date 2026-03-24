from src.core.models import Base, OrgScopedBase, TimestampMixin, cuid_generator


def test_cuid_generator_produces_unique_ids() -> None:
    """CUID2 generator should produce unique string IDs."""
    id1 = cuid_generator()
    id2 = cuid_generator()
    assert isinstance(id1, str)
    assert isinstance(id2, str)
    assert len(id1) > 0
    assert id1 != id2


def test_base_is_declarative_base() -> None:
    """Base should be a DeclarativeBase subclass."""
    assert hasattr(Base, "metadata")
    assert hasattr(Base, "registry")


def test_timestamp_mixin_has_columns() -> None:
    """TimestampMixin should define created_at and updated_at."""
    assert hasattr(TimestampMixin, "created_at")
    assert hasattr(TimestampMixin, "updated_at")


def test_org_scoped_base_is_abstract() -> None:
    """OrgScopedBase should be abstract and have id + org_id columns."""
    assert OrgScopedBase.__abstract__ is True


def test_org_scoped_base_has_id_and_org_id() -> None:
    """OrgScopedBase should define id and org_id mapped columns."""
    assert "id" in OrgScopedBase.__dict__ or hasattr(OrgScopedBase, "id")
    assert "org_id" in OrgScopedBase.__dict__ or hasattr(OrgScopedBase, "org_id")


def test_base_metadata_contains_no_abstract_tables() -> None:
    """Abstract bases should not register tables in metadata."""
    table_names = set(Base.metadata.tables.keys())
    assert "org_scoped_base" not in table_names
