"""
Redis-backed retry queue for failed actions.
Stores failed action payloads with exponential backoff metadata.
"""
from __future__ import annotations

import json
import logging
import time
import uuid

from app.cache.client import get_redis

logger = logging.getLogger(__name__)

_RETRY_KEY = "action_retry_queue"
_MAX_RETRIES = 3
_BACKOFF_BASE = 60  # seconds


async def enqueue_retry(action_type: str, payload: dict, retry_count: int = 0) -> None:
    if retry_count >= _MAX_RETRIES:
        logger.error("Action %s exhausted retries, dropping: %s", action_type, payload)
        return
    backoff = _BACKOFF_BASE * (2 ** retry_count)
    execute_at = time.time() + backoff
    entry = json.dumps({
        "action_id": str(uuid.uuid4()),
        "action_type": action_type,
        "payload": payload,
        "retry_count": retry_count,
        "execute_at": execute_at,
    })
    r = get_redis()
    await r.zadd(_RETRY_KEY, {entry: execute_at})
    logger.info("Enqueued retry for %s (attempt %d, backoff %ds)", action_type, retry_count + 1, backoff)


async def pop_due_retries() -> list[dict]:
    """Return and remove all retry entries whose execute_at <= now."""
    r = get_redis()
    now = time.time()
    entries = await r.zrangebyscore(_RETRY_KEY, 0, now)
    if entries:
        await r.zremrangebyscore(_RETRY_KEY, 0, now)
    return [json.loads(e) for e in entries]
