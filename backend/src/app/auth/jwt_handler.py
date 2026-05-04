from __future__ import annotations

from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.config.settings import settings

_ALGORITHM = settings.auth.jwt_algorithm
_SECRET = settings.auth.secret_key


def create_access_token(
    user_id: str,
    role: str,
    department: str | None = None,
) -> str:
    expire = datetime.now(tz=timezone.utc) + timedelta(
        minutes=settings.auth.jwt_access_token_expire_minutes
    )
    payload = {
        "sub": user_id,
        "role": role,
        "department": department,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(payload, _SECRET, algorithm=_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    expire = datetime.now(tz=timezone.utc) + timedelta(
        days=settings.auth.jwt_refresh_token_expire_days
    )
    payload = {"sub": user_id, "exp": expire, "type": "refresh"}
    return jwt.encode(payload, _SECRET, algorithm=_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises JWTError on invalid/expired tokens."""
    return jwt.decode(token, _SECRET, algorithms=[_ALGORITHM])


def decode_access_token(token: str) -> dict:
    payload = decode_token(token)
    if payload.get("type") != "access":
        raise JWTError("Not an access token")
    return payload


def decode_refresh_token(token: str) -> str:
    payload = decode_token(token)
    if payload.get("type") != "refresh":
        raise JWTError("Not a refresh token")
    return payload["sub"]
