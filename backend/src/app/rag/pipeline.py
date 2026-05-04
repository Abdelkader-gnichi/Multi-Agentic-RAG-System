"""
RAG pipeline orchestrator.

Execution order (all steps are LangGraph-compatible async node functions):
  cache_lookup → enhance → retrieve → fuse → rerank → optimise → generate → reflect → citations → cache_write

The reflection loop re-runs from enhance up to max_reflections times
when the self-reflector signals low quality.
"""
from __future__ import annotations

import logging

from app.agents.state import AgentState
from app.config.settings import settings

logger = logging.getLogger(__name__)


# ── Cache nodes ────────────────────────────────────────────────────────────

async def cache_lookup_node(state: AgentState) -> AgentState:
    """Semantic cache lookup — short-circuits the pipeline on a hit."""
    from app.cache.semantic_cache import lookup
    from app.embeddings import get_embedder

    query = state.get("raw_query", "")
    try:
        embedder = get_embedder()
        embedding = await embedder.embed_query(query)
        cached = await lookup(embedding)
        if cached:
            logger.debug("Cache HIT: %s…", query[:60])
            return {
                **state,
                "cache_hit": True,
                "generated_answer": cached,
                "final_response": cached,
                "citations": [],
                "answer_confidence": 0.95,
            }
    except Exception as exc:
        logger.debug("Cache lookup failed (%s) — proceeding to pipeline", exc)

    return {**state, "cache_hit": False}


async def cache_write_node(state: AgentState) -> AgentState:
    """Write the final answer into the semantic cache (skipped on cache hits)."""
    if state.get("cache_hit"):
        return state

    answer = state.get("generated_answer") or ""
    if not answer:
        return state

    query = state.get("raw_query", "")
    try:
        from app.cache.semantic_cache import store
        from app.embeddings import get_embedder

        embedder = get_embedder()
        embedding = await embedder.embed_query(query)
        await store(
            query_embedding=embedding,
            query_text=query,
            answer_text=answer,
            model_used=settings.llm.default_model,
        )
        logger.debug("Cache WRITE: %s…", query[:60])
    except Exception as exc:
        logger.debug("Cache write failed (%s) — continuing", exc)

    return state


# ── Main entry point ───────────────────────────────────────────────────────

async def run_rag_pipeline(state: AgentState) -> AgentState:
    """
    Execute the full RAG pipeline for a given AgentState.

    Called by every specialist agent (hr_agent, safety_agent, etc.) as a
    drop-in replacement for the Phase 1 _stub_rag function.

    Execution order:
      cache_lookup → [query_decomposer] → enhance → retrieve → fuse → rerank
      → optimise → generate → reflect* → citations → cache_write

    The reflection loop re-enhances and re-retrieves when the self-reflector
    scores the answer below the quality threshold.
    """
    from app.rag.citation_builder import build_citations
    from app.rag.context_optimizer import select_context
    from app.rag.fusion import fuse_and_rank
    from app.rag.generator import generate_answer
    from app.rag.hybrid_retriever import hybrid_retrieve
    from app.rag.query_decomposer import maybe_decompose
    from app.rag.query_enhancer import enhance_query
    from app.rag.reranker import rerank
    from app.rag.self_reflector import reflect

    # 1. Semantic cache — short-circuit if found
    state = await cache_lookup_node(state)
    if state.get("cache_hit"):
        return state

    # 2. Query decomposition for complex multi-topic queries
    state = await maybe_decompose(state)
    if state.get("is_decomposed"):
        state = await build_citations(state)
        state = await cache_write_node(state)
        return state

    max_iter = state.get("max_reflections") or settings.rag.reflection_max_iter

    for iteration in range(max_iter + 1):
        state = await enhance_query(state)     # rewrite + multi-query + HyDE
        state = await hybrid_retrieve(state)   # dense + sparse + fallbacks
        state = await fuse_and_rank(state)     # RRF + normalise + dedup + MMR
        state = await rerank(state)            # cross-encoder or LLM rerank
        state = await select_context(state)    # dynamic-k + stitch + compress
        state = await generate_answer(state)   # LLM generation with citations
        state = await reflect(state)           # quality critique

        score = state.get("reflection_score") or 1.0
        if score >= settings.rag.reflection_threshold:
            break

        if iteration < max_iter:
            logger.info(
                "Reflection retry %d/%d (score=%.2f < %.2f)",
                iteration + 1, max_iter, score, settings.rag.reflection_threshold,
            )

    state = await build_citations(state)   # extract [N] → citation objects
    state = await cache_write_node(state)  # persist answer for future cache hits

    return state
