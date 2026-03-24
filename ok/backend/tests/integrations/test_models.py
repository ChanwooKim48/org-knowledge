"""Tests for integration models and enums."""

from src.integrations.models import Integration, IntegrationStatus, IntegrationType


def test_integration_type_enum_values():
    """IntegrationType enum has all expected values."""
    assert IntegrationType.slack == "slack"
    assert IntegrationType.google_drive == "google_drive"
    assert IntegrationType.email_google == "email_google"
    assert IntegrationType.email_microsoft == "email_microsoft"
    assert IntegrationType.confluence == "confluence"


def test_integration_status_enum_values():
    """IntegrationStatus enum has all expected values."""
    assert IntegrationStatus.active == "active"
    assert IntegrationStatus.disconnected == "disconnected"
    assert IntegrationStatus.error == "error"


def test_integration_model_tablename():
    """Integration model uses correct table name."""
    assert Integration.__tablename__ == "integrations"


def test_integration_model_has_required_columns():
    """Integration model has all required columns."""
    columns = {c.name for c in Integration.__table__.columns}
    required = {"id", "org_id", "integration_type", "status", "config",
                "oauth_access_token", "oauth_refresh_token", "token_expires_at",
                "created_at", "updated_at"}
    assert required.issubset(columns)


def test_integration_model_has_indexes():
    """Integration model has org_id and composite indexes."""
    index_names = {idx.name for idx in Integration.__table__.indexes}
    assert "idx_integrations_org_id" in index_names
    assert "idx_integrations_org_id_type" in index_names


def test_integration_model_generates_cuid2_id():
    """Integration model auto-generates CUID2 ID."""
    integration = Integration(
        org_id="org_test",
        integration_type=IntegrationType.slack,
    )
    assert integration.id is not None
    assert len(integration.id) > 10  # CUID2 is ~24+ chars
