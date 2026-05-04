from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from app.auth.jwt_handler import decode_access_token
from app.auth.roles import Role, has_permission

_bearer = HTTPBearer()


class CurrentUser:
    """Lightweight token-derived user identity (no DB round-trip)."""

    def __init__(self, user_id: str, role: str, department: str | None) -> None:
        self.user_id = user_id
        self.role = role
        self.department = department


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
) -> CurrentUser:
    try:
        payload = decode_access_token(credentials.credentials)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return CurrentUser(
        user_id=payload["sub"],
        role=payload.get("role", Role.EMPLOYEE),
        department=payload.get("department"),
    )


def require_role(min_role: str):
    """FastAPI dependency factory that enforces a minimum role."""

    async def _check(
        current_user: Annotated[CurrentUser, Depends(get_current_user)],
    ) -> CurrentUser:
        if not has_permission(current_user.role, min_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {min_role} role",
            )
        return current_user

    return _check
