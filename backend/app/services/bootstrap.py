from sqlalchemy.ext.asyncio import AsyncSession

from app.services.auth import auth_service


async def bootstrap_defaults(session: AsyncSession) -> None:
    await auth_service.bootstrap_admin(session)
