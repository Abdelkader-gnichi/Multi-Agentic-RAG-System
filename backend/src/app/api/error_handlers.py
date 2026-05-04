"""
RFC 7807 Problem Details error handlers for FastAPI.
All 4xx/5xx responses follow the same JSON structure so clients
can parse errors consistently.
"""
from __future__ import annotations

import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.monitoring.logger import request_id_var

logger = logging.getLogger(__name__)


def _problem(
    status: int,
    title: str,
    detail: str,
    request_id: str,
    extra: dict | None = None,
) -> JSONResponse:
    body: dict = {
        "type": f"https://httpstatuses.com/{status}",
        "title": title,
        "status": status,
        "detail": detail,
        "request_id": request_id,
    }
    if extra:
        body.update(extra)
    return JSONResponse(status_code=status, content=body)


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    req_id = request_id_var.get("-")
    titles = {
        400: "Bad Request",
        401: "Unauthorized",
        403: "Forbidden",
        404: "Not Found",
        409: "Conflict",
        422: "Unprocessable Entity",
        429: "Too Many Requests",
        500: "Internal Server Error",
        502: "Bad Gateway",
        503: "Service Unavailable",
        504: "Gateway Timeout",
    }
    title = titles.get(exc.status_code, "Error")
    return _problem(exc.status_code, title, str(exc.detail), req_id)


async def validation_exception_handler(
    request: Request, exc: RequestValidationError,
) -> JSONResponse:
    req_id = request_id_var.get("-")
    errors = exc.errors()
    # Flatten validation errors into a readable string
    messages = "; ".join(
        f"{' → '.join(str(loc) for loc in e['loc'])}: {e['msg']}"
        for e in errors
    )
    return _problem(
        422,
        "Validation Error",
        messages,
        req_id,
        extra={"errors": errors},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    req_id = request_id_var.get("-")
    logger.exception(
        "Unhandled exception",
        extra={"path": request.url.path, "method": request.method, "request_id": req_id},
    )
    return _problem(
        500,
        "Internal Server Error",
        "An unexpected error occurred. Please try again or contact support.",
        req_id,
    )
