from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    create_refresh_token,
    get_current_user,
    verify_password,
)
from app.auth.password import hash_password
from app.auth.jwt_handler import decode_refresh_token
from app.db.session import get_session
from app.db.repositories.user_repo import UserRepository
from app.models.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse, UserResponse
from app.config.settings import settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(
    body: RegisterRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserResponse:
    repo = UserRepository(session)
    if await repo.get_by_email(body.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    from app.db.models.user import User
    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=body.role,
        department=body.department,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return UserResponse(
        user_id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        department=user.department,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    repo = UserRepository(session)
    user = await repo.get_active_by_email(body.email)
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    access = create_access_token(
        user_id=str(user.id),
        role=user.role,
        department=user.department,
    )
    refresh = create_refresh_token(user_id=str(user.id))
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.auth.jwt_access_token_expire_minutes * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    body: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    from jose import JWTError

    try:
        user_id = decode_refresh_token(body.refresh_token)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        ) from exc

    repo = UserRepository(session)
    import uuid
    user = await repo.get(uuid.UUID(user_id))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    access = create_access_token(
        user_id=str(user.id), role=user.role, department=user.department
    )
    new_refresh = create_refresh_token(user_id=str(user.id))
    return TokenResponse(
        access_token=access,
        refresh_token=new_refresh,
        expires_in=settings.auth.jwt_access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=UserResponse)
async def me(current_user=Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        user_id=current_user.user_id,
        email="",  # JWT doesn't carry email; full DB fetch needed for production
        full_name=None,
        role=current_user.role,
        department=current_user.department,
    )
