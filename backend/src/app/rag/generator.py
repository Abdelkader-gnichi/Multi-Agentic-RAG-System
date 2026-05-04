"""
Answer generation: builds a numbered context block, calls the LLM,
returns the answer with [N] citation markers.
Streaming variant yields tokens for SSE delivery.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator

from app.agents.state import AgentState, RetrievedChunk
from app.config.settings import settings
from app.llm.client import chat_completion
from app.rag.prompt_templates import ANSWER_SYSTEM_PROMPTS, ANSWER_USER_TEMPLATE

logger = logging.getLogger(__name__)

_GENERATION_TIMEOUT = 30.0
_NO_CONTEXT_REPLY = (
    "I don't have specific information in the knowledge base to answer your question. "
    "Please contact your HR department or supervisor for assistance."
)


def _build_context_block(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved chunks as numbered documents for the LLM prompt."""
    parts: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        title = chunk.get("document_title") or "Document"
        dept = chunk.get("department") or ""
        header = f"[{i}] {title}" + (f" ({dept})" if dept else "")
        parts.append(f"{header}\n{chunk['content']}")
    return "\n\n---\n\n".join(parts)


def _system_prompt(domain: str | None) -> str:
    return ANSWER_SYSTEM_PROMPTS.get(domain or "general", ANSWER_SYSTEM_PROMPTS["general"])


def _build_messages(
    system: str,
    history: list[dict],
    context_block: str,
    query: str,
) -> list[dict]:
    msgs: list[dict] = [{"role": "system", "content": system}]
    for turn in history[-6:]:
        msgs.append({"role": turn.get("role", "user"), "content": str(turn.get("content", ""))})
    msgs.append({"role": "user", "content": ANSWER_USER_TEMPLATE.format(context=context_block, query=query)})
    return msgs


async def generate_answer(state: AgentState) -> AgentState:
    """Answer generation LangGraph node (blocking)."""
    chunks = state.get("final_context") or []
    query = state.get("raw_query", "")
    domain = (state.get("intent") or {}).get("domain")
    history = state.get("conversation_history") or []
    fallback_chain = list(state.get("fallback_chain") or [])
    errors = list(state.get("errors") or [])

    if not chunks:
        logger.warning("generate_answer: no context — returning no-context reply")
        return {
            **state,
            "generated_answer": _NO_CONTEXT_REPLY,
            "final_response": _NO_CONTEXT_REPLY,
            "answer_confidence": 0.1,
            "citations": [],
        }

    context_block = _build_context_block(chunks)
    messages = _build_messages(_system_prompt(domain), history, context_block, query)

    try:
        answer = await asyncio.wait_for(
            chat_completion(messages=messages, temperature=0.1, max_tokens=1500),
            timeout=_GENERATION_TIMEOUT,
        )
        answer_text = str(answer).strip()
        confidence = 0.85
    except Exception as exc:
        logger.error("Answer generation failed: %s", exc)
        fallback_chain.append("generation_failed")
        errors.append({"phase": "generation", "error_msg": str(exc), "recoverable": True})
        answer_text = "I encountered an error generating a response. Please try again."
        confidence = 0.0

    return {
        **state,
        "generated_answer": answer_text,
        "final_response": answer_text,
        "answer_confidence": confidence,
        "fallback_chain": fallback_chain,
        "errors": errors,
    }


async def stream_generate(state: AgentState) -> AsyncIterator[str]:
    """
    Streaming generation — yields LLM tokens as they arrive.
    Used by the SSE chat endpoint to push tokens to the client.
    """
    chunks = state.get("final_context") or []
    query = state.get("raw_query", "")
    domain = (state.get("intent") or {}).get("domain")
    history = state.get("conversation_history") or []

    if not chunks:
        yield _NO_CONTEXT_REPLY
        return

    context_block = _build_context_block(chunks)
    messages = _build_messages(_system_prompt(domain), history, context_block, query)

    try:
        stream = await chat_completion(messages=messages, temperature=0.1, max_tokens=1500, stream=True)
        async for token in stream:  # type: ignore[union-attr]
            yield token
    except Exception as exc:
        logger.error("Streaming generation failed: %s", exc)
        yield "I encountered an error generating a response. Please try again."
