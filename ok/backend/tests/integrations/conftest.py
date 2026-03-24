"""Shared fixtures for integration tests."""

# Import models to ensure SQLAlchemy resolves relationships
import src.graph.models  # noqa: F401
import src.ingestion.models  # noqa: F401
import src.integrations.models  # noqa: F401
