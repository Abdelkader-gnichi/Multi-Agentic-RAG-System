from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.exceptions import HTTPException

from app.api.error_handlers import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.api.middleware import RateLimitMiddleware, RequestIDMiddleware
from app.config.settings import settings
from app.monitoring.logger import configure_logging

# Configure structured logging first — before any other imports that log
configure_logging(settings.log_level, settings.log_format)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle events."""
    logger.info("Starting up Enterprise Agentic RAG API", env=settings.app_env)

    # Ensure Elasticsearch index exists
    from app.search.indexer import ensure_index_exists
    try:
        await ensure_index_exists()
        logger.info("Elasticsearch index ready")
    except Exception as exc:
        logger.warning("Elasticsearch index setup failed (continuing)", error=str(exc))

    # Ensure Redis semantic cache index exists
    from app.cache.semantic_cache import ensure_cache_index
    try:
        await ensure_cache_index()
        logger.info("Redis semantic cache index ready")
    except Exception as exc:
        logger.warning("Redis cache index setup failed (continuing)", error=str(exc))

    # Start knowledge base file watcher
    try:
        from app.ingestion.watcher import start_watcher
        watcher = start_watcher()
        app.state.kb_watcher = watcher
        logger.info("KB file watcher started", watch_dir=settings.kb_watcher.watch_dir)
    except Exception as exc:
        logger.warning("KB watcher failed to start (continuing)", error=str(exc))

    yield

    # Shutdown
    logger.info("Shutting down")
    try:
        watcher = getattr(app.state, "kb_watcher", None)
        if watcher:
            watcher.stop()
            watcher.join()
    except Exception:
        pass

    from app.search.client import close_es_client
    from app.cache.client import close_redis
    await close_es_client()
    await close_redis()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Enterprise Agentic RAG API",
        description="Multi-agent RAG system with LangGraph, pgvector, Elasticsearch, and Redis",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
    )

    # Exception handlers (registered before middleware so they apply to all errors)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # Middleware — added in reverse execution order (last added = outermost = executes first)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestIDMiddleware)  # outermost: stamps request ID before anything else

    # Prometheus metrics
    Instrumentator().instrument(app).expose(app, endpoint="/metrics")

    # API routes
    from app.api.v1.router import router as v1_router
    app.include_router(v1_router)

    return app


app = create_app()
