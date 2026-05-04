"""
HTTP middleware:
- RequestIDMiddleware  — stamps every request with a UUID, exposes X-Request-ID header
- RateLimitMiddleware  — per-user sliding-window rate limiting backed by Redis
"""
from __future__ import annotations

import time
import uuid
import logging
from collections.abc import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config.settings import settings
from app.monitoring.logger import request_id_var

logger = logging.getLogger(__name__)

# ── Endpoint-to-limit mapping ─────────────────────────────────────────────

_ROUTE_LIMITS: list[tuple[str, int]] = [
    ("/api/v1/chat", settings.rate_limit.chat_per_minute),
    ("/api/v1/kb/ingest", settings.rate_limit.ingest_per_minute),
    ("/api/v1/actions", settings.rate_limit.actions_per_minute),
]
_DEFAULT_LIMIT = settings.rate_limit.default_per_minute


def _get_limit(path: str) -> int:
    for prefix, limit in _ROUTE_LIMITS:
        if path.startswith(prefix):
            return limit
    return _DEFAULT_LIMIT


def _extract_rate_key(request: Request) -> str:
    """Use the JWT sub claim as the rate-limit key, falling back to client IP."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            from app.auth.jwt_handler import decode_access_token
            payload = decode_access_token(token)
            return f"user:{payload['sub']}"
        except Exception:
            pass
    client_host = request.client.host if request.client else "unknown"
    return f"ip:{client_host}"


# ── Request ID middleware ─────────────────────────────────────────────────

class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Stamps every request with a UUID.
    Sets the `X-Request-ID` response header and binds the ID to the
    `request_id_var` context variable so every log line can include it.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_var.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_var.reset(token)


# ── Rate limit middleware ─────────────────────────────────────────────────

class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding-window rate limiter backed by Redis.
    Skipped entirely when `settings.rate_limit.enabled` is False.
    Skipped for paths that are not under /api/ (health checks, metrics).
    """

    _WINDOW = 60  # seconds

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        if not settings.rate_limit.enabled or not path.startswith("/api/"):
            return await call_next(request)

        limit = _get_limit(path)
        key = _extract_rate_key(request)
        window_key = f"ratelimit:{key}:{path}:{int(time.time()) // self._WINDOW}"

        try:
            from app.cache.client import get_redis
            redis = get_redis()
            count = await redis.incr(window_key)
            if count == 1:
                await redis.expire(window_key, self._WINDOW)

            if count > limit:
                retry_after = self._WINDOW - (int(time.time()) % self._WINDOW)
                return JSONResponse(
                    status_code=429,
                    content={
                        "type": "https://httpstatuses.com/429",
                        "title": "Too Many Requests",
                        "status": 429,
                        "detail": f"Rate limit of {limit} requests/minute exceeded.",
                        "request_id": request_id_var.get("-"),
                    },
                    headers={"Retry-After": str(retry_after)},
                )
        except Exception as exc:
            # Redis unavailable — fail open (allow request through)
            logger.warning("Rate limit check failed (failing open): %s", exc)

        return await call_next(request)
