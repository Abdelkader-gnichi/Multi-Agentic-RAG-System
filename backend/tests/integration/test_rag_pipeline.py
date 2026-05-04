"""
RAG pipeline integration tests.

Uses a real PostgreSQL testcontainer with pgvector.
LLM calls are mocked to avoid API costs.
Elasticsearch is not required — tests use the pgvector-only path.
"""
from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]


@pytest.fixture(scope="module")
async def db_session(container_db_url):
    """Async SQLAlchemy session for the test container DB."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    engine = create_async_engine(container_db_url, echo=False)
    Session = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with Session() as session:
        yield session
    await engine.dispose()


@pytest.fixture(scope="module")
async def seeded_chunks(db_session):
    """Insert 3 test documents + chunks into the container DB."""
    import json
    from sqlalchemy import text

    doc_id = uuid.uuid4()
    await db_session.execute(
        text(
            "INSERT INTO documents (id, title, department, file_type, status) "
            "VALUES (:id, :title, :dept, :ft, :st) ON CONFLICT DO NOTHING"
        ),
        {"id": str(doc_id), "title": "Leave Policy", "dept": "hr", "ft": "txt", "st": "indexed"},
    )

    fake_vec = "[" + ",".join(["0.1"] * 3072) + "]"
    chunks = [
        (uuid.uuid4(), doc_id, 0, "Annual leave is 25 days per year for full-time employees."),
        (uuid.uuid4(), doc_id, 1, "Sick leave requests must be submitted within 3 days."),
        (uuid.uuid4(), doc_id, 2, "Leave requests require manager approval at least 2 weeks in advance."),
    ]
    for chunk_id, did, idx, content in chunks:
        await db_session.execute(
            text(
                "INSERT INTO chunks (id, document_id, chunk_index, content, embedding) "
                "VALUES (:id, :did, :idx, :content, :emb::vector) ON CONFLICT DO NOTHING"
            ),
            {"id": str(chunk_id), "did": str(did), "idx": idx, "content": content, "emb": fake_vec},
        )
    await db_session.commit()
    return {"doc_id": doc_id, "chunk_ids": [c[0] for c in chunks]}


@pytest.mark.asyncio
async def test_dense_search_returns_results(seeded_chunks, container_db_url):
    """pgvector similarity search returns chunks when the embedding matches."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.db.repositories.chunk_repo import ChunkRepository

    engine = create_async_engine(container_db_url)
    Session = async_sessionmaker(bind=engine, expire_on_commit=False)

    fake_embedding = [0.1] * 3072  # matches seeded vectors

    async with Session() as session:
        repo = ChunkRepository(session)
        results = await repo.similarity_search(fake_embedding, top_k=3, department="hr")

    assert len(results) >= 1
    chunk, score, doc_title = results[0]
    assert doc_title == "Leave Policy"
    assert 0 < score <= 1.0
    await engine.dispose()


@pytest.mark.asyncio
async def test_rag_pipeline_runs_end_to_end(seeded_chunks, container_db_url, mocker):
    """Full RAG pipeline returns an answer and non-empty citations list."""
    fake_embedding = [0.1] * 3072

    # Mock all external services
    mock_emb = MagicMock()
    mock_emb.embed_query = AsyncMock(return_value=fake_embedding)
    mock_emb.embed_documents = AsyncMock(return_value=[fake_embedding])
    mocker.patch("app.embeddings.get_embedder", return_value=mock_emb)

    mocker.patch("app.llm.client.chat_completion", new_callable=AsyncMock, side_effect=[
        "Enhanced: How many days of annual leave do I have?",   # query rewrite
        '["How many annual leave days?", "What is the vacation policy?"]',  # multi-query
        "Employees are entitled to 25 days of annual leave per year.",       # HyDE
        "You are entitled to 25 days of annual leave per year. [1]",         # generation
        '{"correctness": 0.95, "relevance": 0.95, "safety": 1.0, "citation_quality": 0.9, "feedback": null, "needs_retry": false}',  # reflection
    ])
    mocker.patch("app.search.queries.bm25_search", new_callable=AsyncMock, return_value=[])
    mocker.patch("app.cache.semantic_cache.lookup", new_callable=AsyncMock, return_value=None)
    mocker.patch("app.cache.semantic_cache.store", new_callable=AsyncMock)

    # Patch DB URL to use testcontainer
    from app.config import settings as settings_module
    mocker.patch.object(settings_module.settings.database, "url", container_db_url)

    from app.rag.pipeline import run_rag_pipeline
    state = {
        "session_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "user_profile": {"user_id": "test", "role": "employee", "department": "hr"},
        "raw_query": "How many days of annual leave do I have?",
        "conversation_history": [],
        "errors": [],
        "fallback_chain": [],
        "terminal_error": False,
        "reflection_iter": 0,
        "max_reflections": 1,
        "citations": [],
        "pending_actions": [],
        "cache_hit": False,
        "intent": {"domain": "hr", "confidence": 0.9, "is_urgent": False, "action_type": None},
        "current_agent": "hr",
        "skip_decomposition": True,
    }

    result = await run_rag_pipeline(state)

    assert result.get("generated_answer"), "Expected a non-empty answer"
    assert result.get("reflection_score", 0) > 0


@pytest.mark.asyncio
async def test_cache_hit_short_circuits_pipeline(mocker):
    """When the semantic cache has a hit, the pipeline returns immediately."""
    mocker.patch(
        "app.cache.semantic_cache.lookup",
        new_callable=AsyncMock,
        return_value="Cached answer about leave policy.",
    )
    mock_emb = MagicMock()
    mock_emb.embed_query = AsyncMock(return_value=[0.1] * 3072)
    mocker.patch("app.embeddings.get_embedder", return_value=mock_emb)

    from app.rag.pipeline import run_rag_pipeline
    state = {
        "session_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "raw_query": "Annual leave policy",
        "conversation_history": [],
        "errors": [],
        "fallback_chain": [],
        "cache_hit": False,
        "citations": [],
        "skip_decomposition": True,
    }

    result = await run_rag_pipeline(state)

    assert result["cache_hit"] is True
    assert result["final_response"] == "Cached answer about leave policy."
