from redis.asyncio import Redis, from_url

from src.core.config import settings

redis_client: Redis | None = from_url(settings.redis_url) if settings.redis_url else None  # type: ignore[no-untyped-call]


async def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis is not configured. Set REDIS_URL environment variable.")
    return redis_client


async def get_redis_client() -> Redis | None:
    """Return Redis client or None if not configured. For non-critical usage."""
    return redis_client
