"""
Chat endpoint — entry point into the LangGraph multi-agent pipeline.
Supports both streaming (SSE) and blocking responses.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.deps import DBSession
from app.auth import get_current_user
from app.models.chat import (
    ConversationResponse,
    ConversationTurnOut,
    QueryRequest,
    QueryResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=None, responses={200: {"model": QueryResponse}})
async def chat(
    body: QueryRequest,
    db: DBSession,
    current_user=Depends(get_current_user),
) -> QueryResponse | StreamingResponse:
    session_id = body.session_id or str(uuid.uuid4())

    if body.stream:
        return StreamingResponse(
            _stream_response(
                query=body.query,
                session_id=session_id,
                user_id=current_user.user_id,
                role=current_user.role,
                department=current_user.department,
                db=db,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Session-ID": session_id,
            },
        )

    # Blocking mode
    from app.agents.supervisor import run_agent
    try:
        result = await asyncio.wait_for(
            run_agent(
                query=body.query,
                session_id=session_id,
                user_id=current_user.user_id,
                role=current_user.role,
                department=current_user.department,
            ),
            timeout=30,
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail="Agent timed out") from exc

    citations = result.get("citations", [])
    citations_data = [
        c.model_dump() if hasattr(c, "model_dump") else (c.dict() if hasattr(c, "dict") else c)
        for c in citations
    ]

    from app.db.repositories.conversation_repo import ConversationRepository
    repo = ConversationRepository(db)
    await repo.append_turn(session_id, current_user.user_id, "user", body.query)
    await repo.append_turn(
        session_id, current_user.user_id, "assistant",
        result.get("final_response", ""),
        citations=citations_data,
    )

    return QueryResponse(
        session_id=session_id,
        answer=result.get("final_response", ""),
        citations=citations,
        confidence=result.get("answer_confidence"),
        fallback_activated=bool(result.get("fallback_chain")),
        action_result=result.get("action_result"),
    )


async def _stream_response(
    query: str,
    session_id: str,
    user_id: str,
    role: str,
    department: str | None,
    db,
):
    yield f"data: {json.dumps({'event': 'session_id', 'session_id': session_id})}\n\n"

    tokens: list[str] = []
    citations_data: list = []

    try:
        from app.agents.supervisor import stream_agent
        async for item in stream_agent(
            query=query,
            session_id=session_id,
            user_id=user_id,
            role=role,
            department=department,
        ):
            if isinstance(item, dict):
                if item.get("event") == "metadata":
                    citations_data = item.get("citations", [])
                yield f"data: {json.dumps(item)}\n\n"
            else:
                tokens.append(item)
                yield f"data: {json.dumps({'event': 'token', 'content': item})}\n\n"

        yield f"data: {json.dumps({'event': 'done'})}\n\n"

    except Exception as exc:
        logger.exception("Streaming agent error")
        yield f"data: {json.dumps({'event': 'error', 'detail': str(exc)})}\n\n"
        return

    # Persist both turns to DB after stream completes
    try:
        from app.db.repositories.conversation_repo import ConversationRepository
        repo = ConversationRepository(db)
        await repo.append_turn(session_id, user_id, "user", query)
        await repo.append_turn(
            session_id, user_id, "assistant",
            "".join(tokens),
            citations=citations_data,
        )
    except Exception as exc:
        logger.warning("Failed to persist conversation to DB: %s", exc)


@router.get("/conversations/{session_id}", response_model=ConversationResponse)
async def get_conversation(
    session_id: str,
    db: DBSession,
    current_user=Depends(get_current_user),
) -> ConversationResponse:
    from app.db.repositories.conversation_repo import ConversationRepository
    repo = ConversationRepository(db)
    turns = await repo.get_turns(session_id, current_user.user_id)
    return ConversationResponse(
        session_id=session_id,
        turns=[
            ConversationTurnOut(
                role=t.role,
                content=t.content,
                timestamp=t.created_at.isoformat(),
                metadata={"citations": t.citations or []},
            )
            for t in turns
        ],
        turn_count=len(turns),
    )


@router.delete("/conversations/{session_id}", status_code=204)
async def delete_conversation(
    session_id: str,
    db: DBSession,
    current_user=Depends(get_current_user),
) -> None:
    from app.cache.session_store import clear_session
    from app.db.repositories.conversation_repo import ConversationRepository
    await clear_session(current_user.user_id, session_id)
    repo = ConversationRepository(db)
    await repo.delete_conversation(session_id, current_user.user_id)
