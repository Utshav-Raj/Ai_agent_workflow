from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import database_manager, get_db_session

engine = database_manager.engine
AsyncSessionLocal = database_manager.session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    async for session in get_db_session():
        yield session
