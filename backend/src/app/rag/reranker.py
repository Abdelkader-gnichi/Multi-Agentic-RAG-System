"""
Re-ranking: cross-encoder (sentence-transformers) primary, LLM-based fallback.
Cross-encoder runs in a ThreadPoolExecutor to avoid blocking the event loop.
"""
from __future__ import annotations

import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor

from app.agents.state import AgentState, RetrievedChunk
from app.config.settings import settings

logger = logging.getLogger(__name__)

_CE_MODEL = "cross-encoder/ms-marco-MiniLM-L-12-v2"
_RERANK_TIMEOUT = 12.0
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="reranker")

# Lazy-loaded singleton
_cross_encoder = None


def _get_cross_encoder():
    global _cross_encoder
    if _cross_encoder is None:
        from sentence_transformers import CrossEncoder
        _cross_encoder = CrossEncoder(_CE_MODEL)
        logger.info("Loaded cross-encoder: %s", _CE_MODEL)
    return _cross_encoder


def _run_cross_encoder_sync(query: str, pairs: list[tuple[str, str]]) -> list[float]:
    model = _get_cross_encoder()
    scores = model.predict(pairs)
    return [float(s) for s in scores]


async def _cross_encoder_rerank(
    query: str,
    chunks: list[RetrievedChunk],
) -> list[RetrievedChunk]:
    pairs = [(query, c["content"]) for c in chunks]
    loop = asyncio.get_event_loop()
    scores = await loop.run_in_executor(
        _EXECUTOR, _run_cross_encoder_sync, query, pairs,
    )
    reranked = [
        {**chunk, "rerank_score": score}
        for chunk, score in zip(chunks, scores)
    ]
    return sorted(reranked, key=lambda c: float(c.get("rerank_score") or 0.0), reverse=True)


async def _llm_rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int,
) -> list[RetrievedChunk]:
    """LLM fallback: ask the model to rank excerpt indices by relevance."""
    from app.llm.client import chat_completion

    numbered = "\n".join(f"[{i}] {c['content'][:300]}" for i, c in enumerate(chunks))
    prompt = (
        f"Question: {query}\n\n"
        f"Rank the following excerpts by relevance (most relevant first).\n"
        f"Return a JSON array of indices only, e.g. [2, 0, 4].\n\n"
        f"{numbered}\n\nRanked indices:"
    )
    try:
        result = await asyncio.wait_for(
            chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=100,
            ),
            timeout=8.0,
        )
        indices = json.loads(str(result))
        if isinstance(indices, list):
            reranked = []
            for rank, idx in enumerate(indices[:top_k]):
                if isinstance(idx, int) and 0 <= idx < len(chunks):
                    reranked.append({**chunks[idx], "rerank_score": 1.0 - rank * 0.1})
            return reranked
    except Exception as exc:
        logger.warning("LLM rerank failed (%s) — returning RRF order", exc)
    return chunks[:top_k]


async def rerank(state: AgentState) -> AgentState:
    """
    Reranking LangGraph node.
    Cross-encoder → LLM rerank fallback → RRF order fallback.
    Input: fused_chunks. Output: reranked_chunks (top_k_rerank items).
    """
    chunks = state.get("fused_chunks") or []
    if not chunks:
        return {**state, "reranked_chunks": []}

    query = state.get("raw_query", "")
    enhanced = state.get("enhanced_queries")
    effective_query = (enhanced[0] if enhanced else None) or query

    top_k = settings.rag.top_k_rerank
    candidates = chunks[:20]  # cross-encoder is quadratic; cap input
    fallback_chain = list(state.get("fallback_chain") or [])

    try:
        reranked = await asyncio.wait_for(
            _cross_encoder_rerank(effective_query, candidates),
            timeout=_RERANK_TIMEOUT,
        )
        reranked = reranked[:top_k]
        logger.debug("Cross-encoder reranked %d → top %d", len(candidates), len(reranked))
    except Exception as exc:
        logger.warning("Cross-encoder failed (%s) — trying LLM rerank", exc)
        fallback_chain.append("cross_encoder_rerank_failed")
        try:
            reranked = await _llm_rerank(effective_query, candidates, top_k)
        except Exception as llm_exc:
            logger.warning("LLM rerank failed (%s) — using RRF order", llm_exc)
            fallback_chain.append("llm_rerank_failed")
            reranked = candidates[:top_k]

    return {**state, "reranked_chunks": reranked, "fallback_chain": fallback_chain}
