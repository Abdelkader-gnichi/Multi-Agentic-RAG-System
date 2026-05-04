"""
Conversation session history backed by Redis Lists.
Keys: session:{user_id}:{session_id}:history
TTL: 24 hours per session, refreshed on each access.
Max: 50 turns (LTRIM applied after each write).
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from app.cache.client import get_redis

logger = logging.getLogger(__name__)

_SESSION_TTL = 86400  # 24 hours
_MAX_TURNS = 50


def _session_key(user_id: str, session_id: str) -> str:
    return f"session:{user_id}:{session_id}:history"


def _meta_key(session_id: str) -> str:
    return f"session_meta:{session_id}"


async def append_turn(
    user_id: str,
    session_id: str,
    role: str,
    content: str,
    metadata: dict | None = None,
) -> None:
    r = get_redis()
    key = _session_key(user_id, session_id)
    turn = json.dumps({
        "role": role,
        "content": content,
        "ts": datetime.now(tz=timezone.utc).isoformat(),
        "metadata": metadata or {},
    })
    await r.rpush(key, turn)
    await r.ltrim(key, -_MAX_TURNS, -1)
    await r.expire(key, _SESSION_TTL)


async def get_history(
    user_id: str,
    session_id: str,
    last_n: int = 20,
) -> list[dict]:
    r = get_redis()
    key = _session_key(user_id, session_id)
    raw = await r.lrange(key, -last_n, -1)
    await r.expire(key, _SESSION_TTL)  # refresh TTL on read
    return [json.loads(item) for item in raw]


async def clear_session(user_id: str, session_id: str) -> None:
    r = get_redis()
    await r.delete(_session_key(user_id, session_id))


async def set_session_metadata(session_id: str, user_id: str, department: str | None) -> None:
    r = get_redis()
    await r.hset(_meta_key(session_id), mapping={
        "user_id": user_id,
        "department": department or "",
    })
    await r.expire(_meta_key(session_id), _SESSION_TTL)
