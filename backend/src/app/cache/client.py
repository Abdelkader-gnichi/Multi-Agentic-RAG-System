from __future__ import annotations

from functools import lru_cache

import redis.asyncio as aioredis

from app.config.settings import settings


@lru_cache(maxsize=1)
def get_redis() -> aioredis.Redis:
    return aioredis.from_url(
        settings.redis.url,
        encoding="utf-8",
        decode_responses=False,  # keep bytes for vector fields
    )


async def close_redis() -> None:
    client = get_redis()
    await client.aclose()
