"""
Query enhancement: rewriting, multi-query expansion, HyDE.
All three LLM calls run in parallel with individual timeouts.
"""
from __future__ import annotations

import asyncio
import json
import logging

from app.agents.state import AgentState
from app.config.settings import settings
from app.llm.client import chat_completion
from app.rag.prompt_templates import (
    HYDE_SYSTEM,
    HYDE_USER,
    MULTI_QUERY_SYSTEM,
    MULTI_QUERY_USER,
    QUERY_REWRITE_SYSTEM,
    QUERY_REWRITE_USER,
)

logger = logging.getLogger(__name__)

_TIMEOUT = 5.0  # per LLM call


async def _rewrite_query(query: str, history_summary: str) -> str:
    try:
        result = await asyncio.wait_for(
            chat_completion(
                messages=[
                    {"role": "system", "content": QUERY_REWRITE_SYSTEM},
                    {"role": "user", "content": QUERY_REWRITE_USER.format(
                        history=history_summary, query=query,
                    )},
                ],
                temperature=0.0,
                max_tokens=200,
            ),
            timeout=_TIMEOUT,
        )
        rewritten = str(result).strip()
        return rewritten or query
    except Exception as exc:
        logger.debug("Query rewrite failed (%s) — using raw query", exc)
        return query


async def _generate_sub_queries(query: str, n: int = 3) -> list[str]:
    try:
        result = await asyncio.wait_for(
            chat_completion(
                messages=[
                    {"role": "system", "content": MULTI_QUERY_SYSTEM.format(n=n)},
                    {"role": "user", "content": MULTI_QUERY_USER.format(query=query, n=n)},
                ],
                temperature=0.5,
                max_tokens=300,
            ),
            timeout=_TIMEOUT,
        )
        parsed = json.loads(str(result))
        if isinstance(parsed, list):
            return [str(q) for q in parsed[:n] if q]
    except Exception as exc:
        logger.debug("Multi-query generation failed (%s) — skipping", exc)
    return []


async def _generate_hyde(query: str) -> str | None:
    try:
        result = await asyncio.wait_for(
            chat_completion(
                messages=[
                    {"role": "system", "content": HYDE_SYSTEM},
                    {"role": "user", "content": HYDE_USER.format(query=query)},
                ],
                temperature=0.7,
                max_tokens=300,
            ),
            timeout=_TIMEOUT,
        )
        doc = str(result).strip()
        return doc or None
    except Exception as exc:
        logger.debug("HyDE generation failed (%s) — skipping", exc)
        return None


def _summarise_history(history: list[dict], max_turns: int = 4) -> str:
    if not history:
        return "(no prior conversation)"
    lines = []
    for turn in history[-max_turns:]:
        role = turn.get("role", "user").capitalize()
        content = str(turn.get("content", ""))[:200]
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


async def enhance_query(state: AgentState) -> AgentState:
    """
    Query enhancement LangGraph node.
    Runs rewrite, multi-query, and HyDE in parallel.
    Every failure degrades gracefully — raw query is the ultimate fallback.
    """
    query = state.get("raw_query", "")
    history = state.get("conversation_history") or []
    history_summary = _summarise_history(history)
    reflection_feedback = state.get("reflection_feedback")

    # On reflection retry, append feedback to steer the new retrieval
    effective_query = query
    if reflection_feedback and (state.get("reflection_iter") or 0) > 0:
        effective_query = f"{query}\n\nHint: {reflection_feedback}"
        logger.debug("Re-enhancing with reflection feedback")

    rewritten, sub_queries, hyde_doc = await asyncio.gather(
        _rewrite_query(effective_query, history_summary),
        _generate_sub_queries(effective_query),
        _generate_hyde(effective_query),
    )

    enhanced_queries = [rewritten] if rewritten != effective_query else []

    fallback_chain = list(state.get("fallback_chain") or [])
    if not enhanced_queries:
        fallback_chain.append("query_rewrite_skip")
    if not sub_queries:
        fallback_chain.append("multi_query_skip")
    if not hyde_doc:
        fallback_chain.append("hyde_skip")

    return {
        **state,
        "enhanced_queries": enhanced_queries,
        "sub_queries": sub_queries,
        "hyde_document": hyde_doc,
        "fallback_chain": fallback_chain,
    }
