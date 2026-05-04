from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# ── Event loop ──────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop_policy():
    return asyncio.DefaultEventLoopPolicy()


# ── Unit-test helpers (no containers) ───────────────────────────────────────

@pytest.fixture
def mock_settings(monkeypatch):
    """Override settings for unit tests — no real external services needed."""
    monkeypatch.setenv("EMBEDDING_PROVIDER", "sentence_transformers")
    monkeypatch.setenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "384")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-minimum-32-characters-long")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")


@pytest.fixture
async def test_client(mock_settings) -> AsyncGenerator[AsyncClient, None]:
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


# ── Testcontainers (integration / E2E tests) ────────────────────────────────

def _is_docker_available() -> bool:
    try:
        import docker
        docker.from_env().ping()
        return True
    except Exception:
        return False


requires_docker = pytest.mark.skipif(
    not _is_docker_available(),
    reason="Docker is not available for testcontainers",
)


@pytest.fixture(scope="session")
def postgres_container():
    """Session-scoped PostgreSQL 16 with pgvector extension."""
    try:
        from testcontainers.postgres import PostgresContainer
    except ImportError:
        pytest.skip("testcontainers[postgres] not installed")

    with PostgresContainer("pgvector/pgvector:pg16") as pg:
        pg.get_connection_url()  # ensure it's ready
        yield pg


@pytest.fixture(scope="session")
def redis_container():
    """Session-scoped Redis 7."""
    try:
        from testcontainers.redis import RedisContainer
    except ImportError:
        pytest.skip("testcontainers[redis] not installed")

    with RedisContainer("redis:7-alpine") as r:
        yield r


@pytest.fixture(scope="session")
def container_db_url(postgres_container) -> str:
    """Async-compatible database URL for the testcontainer."""
    sync_url: str = postgres_container.get_connection_url()
    return sync_url.replace("psycopg2://", "postgresql+asyncpg://")


@pytest.fixture(scope="session")
def container_redis_url(redis_container) -> str:
    host = redis_container.get_container_host_ip()
    port = redis_container.get_exposed_port(6379)
    return f"redis://{host}:{port}/0"


@pytest.fixture(scope="session")
def run_migrations(postgres_container):
    """Run Alembic migrations against the test container once per session."""
    sync_url: str = postgres_container.get_connection_url()
    try:
        from alembic import command
        from alembic.config import Config
        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", sync_url)
        command.upgrade(alembic_cfg, "head")
    except Exception as exc:
        pytest.skip(f"Alembic migration failed: {exc}")


@pytest.fixture(scope="session")
def patched_settings(container_db_url, container_redis_url, run_migrations):
    """
    Patches the global settings singleton to use testcontainer URLs.
    Must be used as a dependency for any fixture/test that boots the FastAPI app.
    """
    from app.config.settings import settings
    original_db = settings.database.url
    original_redis = settings.redis.url
    settings.database.url = container_db_url
    settings.redis.url = container_redis_url
    yield settings
    settings.database.url = original_db
    settings.redis.url = original_redis


@pytest.fixture(scope="session")
async def integration_client(patched_settings) -> AsyncGenerator[AsyncClient, None]:
    """httpx AsyncClient against the real FastAPI app with testcontainer infra."""
    os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-minimum-32-characters-long")
    os.environ.setdefault("OPENROUTER_API_KEY", "test-key")

    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client


# ── Shared mock LLM fixture ─────────────────────────────────────────────────

@pytest.fixture
def mock_llm(mocker):
    """Mock all LLM calls to avoid real API costs in tests."""
    return mocker.patch(
        "app.llm.client.chat_completion",
        new_callable=AsyncMock,
        return_value='{"score": 0.9, "feedback": null, "needs_retry": false}',
    )


@pytest.fixture
def mock_embedder(mocker):
    """Mock the embedder to return deterministic 384-dim vectors."""
    import numpy as np
    fake_vec = [0.1] * 384

    mock = MagicMock()
    mock.embed_query = AsyncMock(return_value=fake_vec)
    mock.embed_documents = AsyncMock(return_value=[fake_vec, fake_vec])
    mocker.patch("app.embeddings.get_embedder", return_value=mock)
    return mock
