from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import settings

engine = (
    create_async_engine(
        settings.database_url,
        pool_size=10,
        max_overflow=20,
    )
    if settings.database_url
    else None
)

async_session = async_sessionmaker(engine, expire_on_commit=False) if engine else None


async def get_db_session() -> AsyncGenerator[AsyncSession]:
    if async_session is None:
        raise RuntimeError("Database is not configured. Set DATABASE_URL environment variable.")
    async with async_session() as session:
        yield session


async def get_scoped_session(session: AsyncSession, org_id: str) -> AsyncGenerator[AsyncSession]:
    """Provide a session with RLS org_id context set."""
    # SET doesn't support parameterized queries in PostgreSQL; org_id is from our own DB
    await session.execute(text(f"SET app.current_org_id = '{org_id}'"))
    yield session
