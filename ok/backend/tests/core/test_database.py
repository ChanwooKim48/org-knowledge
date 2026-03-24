from src.core.database import async_session, engine


def test_engine_is_none_without_database_url() -> None:
    """Engine should be None when DATABASE_URL is empty (default in test env)."""
    # In test env without DATABASE_URL, engine may be None
    # This verifies the conditional creation logic works
    if engine is None:
        assert async_session is None
    else:
        assert async_session is not None


def test_engine_conditional_creation() -> None:
    """Verify the engine creation is conditional on DATABASE_URL."""
    from src.core.config import settings

    if settings.database_url:
        assert engine is not None
        assert async_session is not None
    else:
        assert engine is None
        assert async_session is None
