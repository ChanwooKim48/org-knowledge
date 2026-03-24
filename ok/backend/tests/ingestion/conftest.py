"""Ingestion test configuration.

Import graph models to ensure SQLAlchemy can resolve the
IngestionSource → EntitySource relationship during tests.
"""

import src.graph.models  # noqa: F401 — register EntitySource with SQLAlchemy mapper
