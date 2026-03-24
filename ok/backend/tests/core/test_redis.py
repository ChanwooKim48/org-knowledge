from src.core.redis import redis_client


def test_redis_client_created_when_url_configured() -> None:
    """Redis client should be created when REDIS_URL is set."""
    from src.core.config import settings

    if settings.redis_url:
        assert redis_client is not None
    else:
        assert redis_client is None
