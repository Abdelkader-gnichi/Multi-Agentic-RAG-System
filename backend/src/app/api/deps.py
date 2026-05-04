"""FastAPI dependency providers shared across routers."""
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import CurrentUser, get_current_user, require_role
from app.db.session import get_session

# Re-export for convenient import in routers
DBSession = Annotated[AsyncSession, Depends(get_session)]
AuthUser = Annotated[CurrentUser, Depends(get_current_user)]

__all__ = ["DBSession", "AuthUser", "get_current_user", "require_role"]
