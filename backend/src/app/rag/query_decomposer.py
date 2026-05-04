"""
Query decomposer for multi-hop complex questions.

When a query contains multiple independent topics, this node splits it into
atomic sub-queries, runs the RAG pipeline on each, and merges the answers.

Triggered only when the LLM classifier detects multiple distinct intents.
Sub-pipelines run with skip_decomposition=True to prevent recursion.
"""
from __future__ import annotations

import asyncio
import json
import logging

from app.agents.state import AgentState
from app.config.settings import settings
from app.llm.client import chat_completion
from app.rag.prompt_templates import DECOMPOSE_SYSTEM, DECOMPOSE_USER

logger = logging.getLogger(__name__)

_DECOMPOSE_TIMEOUT = 6.0


async def _classify_decomposition(query: str) -> tuple[bool, list[str]]:
    try:
        raw = await asyncio.wait_for(
            chat_completion(
                messages=[
                    {"role": "system", "content": DECOMPOSE_SYSTEM},
                    {"role": "user", "content": DECOMPOSE_USER.format(query=query)},
                ],
                temperature=0.0,
                max_tokens=200,
            ),
            timeout=_DECOMPOSE_TIMEOUT,
        )
        parsed = json.loads(str(raw))
        if parsed.get("decompose"):
            sub_queries = [q for q in (parsed.get("sub_queries") or []) if isinstance(q, str) and q.strip()]
            if len(sub_queries) >= 2:
                return True, sub_queries[:3]  # max 3 sub-queries
    except Exception as exc:
        logger.debug("Decomposition classifier failed (%s) — skipping decomposition", exc)
    return False, []


async def _run_sub_pipeline(state: AgentState, sub_query: str) -> AgentState:
    from app.rag.pipeline import run_rag_pipeline
    sub_state = {
        **state,
        "raw_query": sub_query,
        "skip_decomposition": True,
        # Reset retrieval state for a clean sub-run
        "dense_chunks": [],
        "sparse_chunks": [],
        "hyde_chunks": [],
        "fused_chunks": [],
        "reranked_chunks": [],
        "final_context": [],
        "generated_answer": None,
        "citations": [],
        "cache_hit": False,
        "reflection_iter": 0,
        "reflection_feedback": None,
    }
    return await run_rag_pipeline(sub_state)


async def maybe_decompose(state: AgentState) -> AgentState:
    """
    Detects multi-topic queries and runs sub-pipelines if needed.
    Returns state unchanged if decomposition is not required.
    Returns state with is_decomposed=True and merged answer if decomposed.
    """
    if state.get("skip_decomposition"):
        return state

    query = state.get("raw_query", "")

    should_decompose, sub_queries = await _classify_decomposition(query)
    if not should_decompose:
        return state

    logger.info("Decomposing query into %d sub-queries", len(sub_queries))

    # Run sub-pipelines concurrently
    sub_results = await asyncio.gather(
        *[_run_sub_pipeline(state, sq) for sq in sub_queries],
        return_exceptions=True,
    )

    answer_parts: list[str] = []
    all_citations: list = []

    for sq, result in zip(sub_queries, sub_results):
        if isinstance(result, Exception):
            logger.warning("Sub-pipeline failed for '%s': %s", sq, result)
            continue
        answer = (result.get("generated_answer") or "").strip()
        if answer:
            answer_parts.append(f"**{sq}**\n\n{answer}")
            all_citations.extend(result.get("citations") or [])

    if not answer_parts:
        # All sub-pipelines failed — fall through to normal pipeline
        return state

    merged_answer = "\n\n---\n\n".join(answer_parts)

    return {
        **state,
        "is_decomposed": True,
        "generated_answer": merged_answer,
        "final_response": merged_answer,
        "citations": all_citations,
    }
