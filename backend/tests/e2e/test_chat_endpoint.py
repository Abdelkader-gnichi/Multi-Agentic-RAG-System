"""
End-to-end tests for the chat API.

Uses the full FastAPI app with testcontainer-backed infra.
LLM calls are mocked to avoid API costs and ensure deterministic responses.
"""
from __future__ import annotations

import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

pytestmark = [pytest.mark.asyncio, pytest.mark.e2e]

_TEST_ANSWER = "You are entitled to 25 days of annual leave per year. [1]"


@pytest.fixture(autouse=True)
def mock_pipeline_deps(mocker):
    """Mock all external dependencies so the pipeline runs without real services."""
    fake_vec = [0.1] * 3072

    mock_emb = MagicMock()
    mock_emb.embed_query = AsyncMock(return_value=fake_vec)
    mock_emb.embed_documents = AsyncMock(return_value=[fake_vec])
    mocker.patch("app.embeddings.get_embedder", return_value=mock_emb)

    # LLM: intent classifier → enhanced query → multi-query → HyDE → generation → reflection
    mocker.patch("app.llm.client.chat_completion", new_callable=AsyncMock, side_effect=[
        '{"domain": "hr", "confidence": 0.95, "is_urgent": false, "action_type": null}',
        "How many annual leave days do employees get?",
        '["annual leave days", "vacation policy"]',
        "Employees get 25 days annual leave.",
        _TEST_ANSWER,
        '{"correctness": 0.95, "relevance": 0.95, "safety": 1.0, "citation_quality": 0.9, "feedback": null, "needs_retry": false}',
    ] * 4)  # enough for all test functions

    mocker.patch("app.search.queries.bm25_search", new_callable=AsyncMock, return_value=[])
    mocker.patch("app.cache.semantic_cache.lookup", new_callable=AsyncMock, return_value=None)
    mocker.patch("app.cache.semantic_cache.store", new_callable=AsyncMock)
    mocker.patch("app.db.repositories.chunk_repo.ChunkRepository.similarity_search",
                 new_callable=AsyncMock, return_value=[])
    mocker.patch("app.cache.session_store.append_turn", new_callable=AsyncMock)
    mocker.patch("app.cache.session_store.get_history", new_callable=AsyncMock, return_value=[])


@pytest.fixture
async def auth_token(test_client, mocker):
    """Obtain a JWT by logging in (mocks the DB user lookup)."""
    from app.db.models.user import User
    import uuid as _uuid
    from passlib.hash import bcrypt

    fake_user = MagicMock(spec=User)
    fake_user.id = _uuid.UUID("00000000-0000-0000-0000-000000000001")
    fake_user.email = "employee@company.com"
    fake_user.hashed_password = bcrypt.hash("password123")
    fake_user.role = "employee"
    fake_user.department = "hr"
    fake_user.is_active = True

    mocker.patch(
        "app.db.repositories.user_repo.UserRepository.get_active_by_email",
        new_callable=AsyncMock,
        return_value=fake_user,
    )

    resp = await test_client.post(
        "/api/v1/auth/login",
        json={"email": "employee@company.com", "password": "password123"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_health_check(test_client):
    """Health endpoint is reachable without authentication."""
    resp = await test_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data


@pytest.mark.asyncio
async def test_blocking_chat_returns_answer(test_client, auth_token, mocker):
    """POST /chat (blocking mode) returns an answer."""
    mocker.patch(
        "app.db.repositories.conversation_repo.ConversationRepository.append_turn",
        new_callable=AsyncMock,
    )

    resp = await test_client.post(
        "/api/v1/chat",
        json={"query": "How many days of annual leave do I have?", "stream": False},
        headers={"Authorization": f"Bearer {auth_token}"},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "answer" in data
    assert "session_id" in data


@pytest.mark.asyncio
async def test_streaming_chat_sends_sse_events(test_client, auth_token, mocker):
    """POST /chat (streaming mode) sends SSE events including session_id and done."""
    mocker.patch(
        "app.db.repositories.conversation_repo.ConversationRepository.append_turn",
        new_callable=AsyncMock,
    )
    mocker.patch(
        "app.db.repositories.conversation_repo.ConversationRepository.get_or_create_conversation",
        new_callable=AsyncMock,
    )

    resp = await test_client.post(
        "/api/v1/chat",
        json={"query": "What is the leave policy?", "stream": True},
        headers={"Authorization": f"Bearer {auth_token}"},
    )

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")

    raw = resp.text
    events = []
    for line in raw.splitlines():
        if line.startswith("data: "):
            try:
                events.append(json.loads(line[6:]))
            except json.JSONDecodeError:
                pass

    event_names = [e.get("event") for e in events]
    assert "session_id" in event_names
    assert "done" in event_names


@pytest.mark.asyncio
async def test_get_conversation_history_returns_turns(test_client, auth_token, mocker):
    """GET /chat/conversations/{session_id} returns persisted turns."""
    from app.db.models.conversation import ConversationTurn
    from datetime import datetime, timezone
    import uuid

    fake_turn = MagicMock(spec=ConversationTurn)
    fake_turn.role = "user"
    fake_turn.content = "What is the leave policy?"
    fake_turn.created_at = datetime.now(tz=timezone.utc)
    fake_turn.citations = []

    mocker.patch(
        "app.db.repositories.conversation_repo.ConversationRepository.get_turns",
        new_callable=AsyncMock,
        return_value=[fake_turn],
    )

    session_id = str(uuid.uuid4())
    resp = await test_client.get(
        f"/api/v1/chat/conversations/{session_id}",
        headers={"Authorization": f"Bearer {auth_token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == session_id
    assert len(data["turns"]) == 1
    assert data["turns"][0]["role"] == "user"


@pytest.mark.asyncio
async def test_delete_conversation_clears_history(test_client, auth_token, mocker):
    """DELETE /chat/conversations/{session_id} returns 204 and clears both stores."""
    mocker.patch(
        "app.cache.session_store.clear_session",
        new_callable=AsyncMock,
    )
    mocker.patch(
        "app.db.repositories.conversation_repo.ConversationRepository.delete_conversation",
        new_callable=AsyncMock,
        return_value=True,
    )

    session_id = str(uuid.uuid4())
    resp = await test_client.delete(
        f"/api/v1/chat/conversations/{session_id}",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_rate_limit_returns_429_after_excess_requests(test_client, auth_token, mocker):
    """Excess requests to /chat return 429 Too Many Requests."""
    redis_mock = MagicMock()
    # Simulate counter already at limit + 1
    redis_mock.incr = AsyncMock(return_value=999)
    redis_mock.expire = AsyncMock()
    mocker.patch("app.cache.client.get_redis", return_value=redis_mock)

    resp = await test_client.post(
        "/api/v1/chat",
        json={"query": "test", "stream": False},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers


@pytest.mark.asyncio
async def test_unauthenticated_request_returns_401(test_client):
    """Requests without a Bearer token return 401."""
    resp = await test_client.post(
        "/api/v1/chat",
        json={"query": "Hello?", "stream": False},
    )
    assert resp.status_code == 401
