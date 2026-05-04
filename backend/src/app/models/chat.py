from __future__ import annotations

from pydantic import BaseModel, Field


class Citation(BaseModel):
    index: int
    chunk_id: str
    document_title: str
    span_text: str
    span_start: int | None = None
    span_end: int | None = None


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    session_id: str | None = None
    stream: bool = True


class QueryResponse(BaseModel):
    session_id: str
    answer: str
    citations: list[Citation] = []
    answer_mode: str = "hybrid"
    confidence: float | None = None
    fallback_activated: bool = False
    action_result: dict | None = None


class ConversationTurnOut(BaseModel):
    role: str
    content: str
    timestamp: str
    metadata: dict = {}


class ConversationResponse(BaseModel):
    session_id: str
    turns: list[ConversationTurnOut]
    turn_count: int
