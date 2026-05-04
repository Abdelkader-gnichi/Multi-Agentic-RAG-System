from __future__ import annotations

import pytest
from jose import JWTError

from app.auth.jwt_handler import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
)
from app.auth.password import hash_password, verify_password
from app.auth.roles import Role, has_permission


def test_password_hash_verify():
    plain = "MySecret123!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("wrong", hashed)


def test_access_token_roundtrip():
    token = create_access_token(user_id="user-123", role="employee", department="hr")
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "employee"
    assert payload["department"] == "hr"
    assert payload["type"] == "access"


def test_refresh_token_roundtrip():
    token = create_refresh_token(user_id="user-456")
    user_id = decode_refresh_token(token)
    assert user_id == "user-456"


def test_access_token_rejected_as_refresh():
    token = create_access_token(user_id="user-789", role="admin")
    with pytest.raises(JWTError):
        decode_refresh_token(token)


def test_role_hierarchy():
    assert has_permission("admin", "admin")
    assert has_permission("admin", "moderator")
    assert has_permission("admin", "employee")
    assert has_permission("moderator", "employee")
    assert has_permission("moderator", "moderator")
    assert not has_permission("employee", "moderator")
    assert not has_permission("employee", "admin")
    assert not has_permission("moderator", "admin")
    assert not has_permission("unknown_role", "employee")
