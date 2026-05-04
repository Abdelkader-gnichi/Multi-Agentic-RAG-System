"""
LangGraph shared state flowing through all agent nodes.
All fields are optional (total=False) — each node updates only what it touches.
"""
from __future__ import annotations

from datetime import datetime
from typing import TypedDict


class UserProfile(TypedDict, total=False):
    user_id: str
    name: str
    email: str
    department: str
    role: str


class IntentClassification(TypedDict, total=False):
    domain: str           # hr | safety | maintenance | onboarding | action | general
    confidence: float
    is_urgent: bool
    action_type: str | None  # email | book_off | schedule_meeting | report_failure | None


class RetrievedChunk(TypedDict, total=False):
    chunk_id: str
    document_id: str
    document_title: str
    content: str
    chunk_index: int
    department: str | None
    score: float
    rrf_score: float
    rerank_score: float
    source: str            # dense | sparse | hyde | multi_query


class RetrievalMetadata(TypedDict, total=False):
    strategies_used: list[str]
    fallback_activated: bool
    fallback_reason: str | None
    dense_latency_ms: int
    sparse_latency_ms: int
    total_before_fusion: int
    total_after_mmr: int
    token_count_context: int


class Citation(TypedDict, total=False):
    index: int
    chunk_id: str
    document_title: str
    span_text: str
    span_start: int | None
    span_end: int | None


class ActionRequest(TypedDict, total=False):
    action_id: str
    action_type: str
    payload: dict
    validated: bool
    retry_count: int


class ActionResult(TypedDict, total=False):
    action_id: str
    success: bool
    message: str
    timestamp: str
    reference_id: str | None


class ErrorRecord(TypedDict, total=False):
    phase: str
    error_msg: str
    timestamp: str
    recoverable: bool


class ConversationTurn(TypedDict, total=False):
    role: str
    content: str
    timestamp: str
    metadata: dict


class AgentState(TypedDict, total=False):
    # ── Identity ────────────────────────────────────────────────
    session_id: str
    user_id: str
    user_profile: UserProfile
    current_agent: str
    intent: IntentClassification
    turn_number: int

    # ── Input ───────────────────────────────────────────────────
    raw_query: str
    conversation_history: list[ConversationTurn]

    # ── Query enhancement ────────────────────────────────────────
    enhanced_queries: list[str]
    hyde_document: str | None
    sub_queries: list[str]

    # ── Retrieval ────────────────────────────────────────────────
    dense_chunks: list[RetrievedChunk]
    sparse_chunks: list[RetrievedChunk]
    hyde_chunks: list[RetrievedChunk]
    retrieval_metadata: RetrievalMetadata
    cache_hit: bool

    # ── Fusion & re-ranking ──────────────────────────────────────
    fused_chunks: list[RetrievedChunk]
    reranked_chunks: list[RetrievedChunk]
    final_context: list[RetrievedChunk]

    # ── Generation ───────────────────────────────────────────────
    generated_answer: str | None
    citations: list[Citation]
    answer_confidence: float
    generation_mode: str  # extractive | abstractive | hybrid

    # ── Self-reflection ──────────────────────────────────────────
    reflection_score: float
    reflection_feedback: str | None
    reflection_iter: int
    max_reflections: int

    # ── Actions ─────────────────────────────────────────────────
    action_required: bool
    action_request: ActionRequest | None
    action_result: ActionResult | None
    pending_actions: list[ActionRequest]

    # ── Domain-specific context ──────────────────────────────────
    machine_context: dict | None   # extracted machine IDs / error codes (maintenance)

    # ── Error / fallback ────────────────────────────────────────
    errors: list[ErrorRecord]
    fallback_chain: list[str]
    terminal_error: bool

    # ── Query decomposition ──────────────────────────────────────
    is_decomposed: bool         # True when multi-hop decomposition was used
    skip_decomposition: bool    # Guard to prevent recursion in sub-pipelines

    # ── Final output ─────────────────────────────────────────────
    final_response: str | None
    stream_token_budget: int
