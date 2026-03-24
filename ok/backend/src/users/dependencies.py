from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db_session
from src.core.dependencies import OrgContext, get_org_context
from src.users.service import UserService


async def get_user_service(
    session: AsyncSession = Depends(get_db_session),
    org_context: OrgContext = Depends(get_org_context),
) -> UserService:
    return UserService(session=session, org_context=org_context)
