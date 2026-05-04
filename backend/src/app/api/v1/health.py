from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from fastapi import APIRouter
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


async def _check_postgres() -> str:
    try:
        from app.db.session import engine
        async with engine.connect() as conn:
            from sqlalchemy import text
            await conn.execute(text("SELECT 1"))
        return "ok"
    except Exception as exc:
        logger.warning("Health check — postgres failed: %s", exc)
        return "error"


async def _check_elasticsearch() -> str:
    try:
        from app.search.client import get_es_client
        client = get_es_client()
        info = await client.cluster.health(timeout="3s")
        return "ok" if info["status"] in ("green", "yellow") else "degraded"
    except Exception as exc:
        logger.warning("Health check — elasticsearch failed: %s", exc)
        return "error"


async def _check_redis() -> str:
    try:
        from app.cache.client import get_redis
        r = get_redis()
        result = await r.ping()
        return "ok" if result else "error"
    except Exception as exc:
        logger.warning("Health check — redis failed: %s", exc)
        return "error"


@router.get("")
async def health_check() -> JSONResponse:
    pg, es, redis = await asyncio.gather(
        _check_postgres(),
        _check_elasticsearch(),
        _check_redis(),
    )
    services = {"postgres": pg, "elasticsearch": es, "redis": redis}
    all_ok = all(v == "ok" for v in services.values())
    any_ok = any(v == "ok" for v in services.values())

    if all_ok:
        overall = "healthy"
        http_status = 200
    elif any_ok:
        overall = "degraded"
        http_status = 200
    else:
        overall = "unhealthy"
        http_status = 503

    return JSONResponse(
        status_code=http_status,
        content={
            "status": overall,
            "services": services,
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        },
    )
