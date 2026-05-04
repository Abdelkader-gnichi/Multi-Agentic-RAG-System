"""
Structured logging setup using structlog.

JSON output in production, human-readable in development.
Every log event automatically includes `request_id` from the request context var.
"""
from __future__ import annotations

import logging
import sys
from contextvars import ContextVar

import structlog

# Context var set by RequestIDMiddleware for every incoming request
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def _add_request_id(logger: object, method: str, event_dict: dict) -> dict:
    event_dict["request_id"] = request_id_var.get("-")
    return event_dict


def configure_logging(log_level: str = "INFO", log_format: str = "json") -> None:
    """
    Configure structlog and stdlib logging.
    Call once at application startup.
    """
    level = getattr(logging, log_level.upper(), logging.INFO)

    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _add_request_id,
        structlog.processors.StackInfoRenderer(),
    ]

    if log_format == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=shared_processors + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    # Suppress noisy third-party loggers in production
    for noisy in ("uvicorn.access", "httpx", "httpcore", "elastic_transport"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
