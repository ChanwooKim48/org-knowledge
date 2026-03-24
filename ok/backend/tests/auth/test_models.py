from src.auth.models import Organization, User, UserRole
from src.core.models import Base


def test_organization_table_name() -> None:
    """Organization model should map to 'organizations' table."""
    assert Organization.__tablename__ == "organizations"


def test_organization_columns() -> None:
    """Organization should have id, name, clerk_org_id, created_at, updated_at columns."""
    columns = {c.name for c in Organization.__table__.columns}
    assert columns == {"id", "name", "clerk_org_id", "created_at", "updated_at"}


def test_organization_clerk_org_id_is_unique() -> None:
    """clerk_org_id column should be unique."""
    col = Organization.__table__.c.clerk_org_id
    assert col.unique is True


def test_organization_id_is_text_pk() -> None:
    """Organization id should be TEXT primary key (CUID2)."""
    col = Organization.__table__.c.id
    assert col.primary_key is True
    assert str(col.type) == "TEXT"


def test_user_table_name() -> None:
    """User model should map to 'users' table."""
    assert User.__tablename__ == "users"


def test_user_columns() -> None:
    """User should have all required columns."""
    columns = {c.name for c in User.__table__.columns}
    expected = {"id", "org_id", "clerk_user_id", "email", "display_name", "role", "status", "created_at", "updated_at"}
    assert columns == expected


def test_user_org_id_foreign_key() -> None:
    """User.org_id should have a foreign key to organizations.id."""
    col = User.__table__.c.org_id
    fk_targets = [fk.target_fullname for fk in col.foreign_keys]
    assert "organizations.id" in fk_targets


def test_user_role_enum_values() -> None:
    """UserRole enum should have owner, admin, member values."""
    assert set(UserRole) == {UserRole.owner, UserRole.admin, UserRole.member}


def test_user_inherits_org_scoped_base() -> None:
    """User should inherit from OrgScopedBase (which inherits from Base)."""
    assert issubclass(User, Base)


def test_organization_registered_in_metadata() -> None:
    """Organization table should be in Base metadata."""
    assert "organizations" in Base.metadata.tables


def test_user_registered_in_metadata() -> None:
    """User table should be in Base metadata."""
    assert "users" in Base.metadata.tables


def test_user_indexes_exist() -> None:
    """User table should have indexes on org_id, clerk_user_id, and email."""
    index_names = {idx.name for idx in User.__table__.indexes}
    assert "idx_users_org_id" in index_names
    assert "idx_users_clerk_user_id" in index_names
    assert "idx_users_email" in index_names
