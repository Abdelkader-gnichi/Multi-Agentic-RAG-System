"""
Hybrid retrieval: dense (pgvector) + sparse (Elasticsearch BM25) in parallel.
HyDE and multi-query dense runs are best-effort additions.
Fallback cascade: ES-only → pgvector-only → PostgreSQL full-text.
"""
from __future__ import annotations

import asyncio
import logging
import time

from app.agents.state import AgentState, RetrievalMetadata, RetrievedChunk
from app.config.settings import settings

logger = logging.getLogger(__name__)

_RETRIEVAL_TIMEOUT = 8.0


# ── Domain → department mapping ────────────────────────────────────────────

def _domain_to_department(domain: str | None, user_profile: dict | None = None) -> str | None:
    if domain in ("general", "action", None):
        return None
    if domain == "safety":
        return "factory_safety"
    if domain == "onboarding":
        return (user_profile or {}).get("department")
    return domain  # "hr", "maintenance" map directly


# ── Converters ─────────────────────────────────────────────────────────────

def _orm_to_retrieved(chunk: object, score: float, doc_title: str, source: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=str(chunk.id),  # type: ignore[attr-defined]
        document_id=str(chunk.document_id),  # type: ignore[attr-defined]
        document_title=doc_title,
        content=chunk.content,  # type: ignore[attr-defined]
        chunk_index=chunk.chunk_index,  # type: ignore[attr-defined]
        department=None,
        score=float(score),
        rrf_score=0.0,
        rerank_score=0.0,
        source=source,
    )


def _es_to_retrieved(hit: dict) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=hit["chunk_id"],
        document_id=hit["document_id"],
        document_title=hit.get("title") or "",
        content=hit["content"],
        chunk_index=0,
        department=hit.get("department"),
        score=float(hit.get("score", 0.0)),
        rrf_score=0.0,
        rerank_score=0.0,
        source="sparse",
    )


# ── Low-level search helpers ───────────────────────────────────────────────

async def _dense_search(
    query_text: str,
    top_k: int,
    department: str | None,
    source_label: str = "dense",
) -> list[RetrievedChunk]:
    from app.db.repositories.chunk_repo import ChunkRepository
    from app.db.session import AsyncSessionLocal
    from app.embeddings import get_embedder

    embedder = get_embedder()
    embedding = await embedder.embed_query(query_text)

    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)
        results = await repo.similarity_search(embedding, top_k=top_k, department=department)

    return [_orm_to_retrieved(c, score, doc_title, source_label) for c, score, doc_title in results]


async def _sparse_search(
    query_text: str,
    top_k: int,
    department: str | None,
) -> list[RetrievedChunk]:
    from app.search.queries import bm25_search

    hits = await bm25_search(query_text, top_k=top_k, department=department)
    return [_es_to_retrieved(h) for h in hits]


async def _fulltext_fallback(
    query_text: str,
    top_k: int,
    department: str | None,
) -> list[RetrievedChunk]:
    from app.db.repositories.chunk_repo import ChunkRepository
    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)
        results = await repo.fulltext_search(query_text, top_k=top_k, department=department)
    return [_orm_to_retrieved(c, score, doc_title, "fulltext") for c, score, doc_title in results]


async def _safe_dense(
    query: str, top_k: int, department: str | None, label: str,
) -> tuple[list[RetrievedChunk], str | None]:
    try:
        chunks = await asyncio.wait_for(_dense_search(query, top_k, department, label), timeout=_RETRIEVAL_TIMEOUT)
        return chunks, None
    except Exception as exc:
        return [], str(exc)


async def _safe_sparse(
    query: str, top_k: int, department: str | None,
) -> tuple[list[RetrievedChunk], str | None]:
    try:
        chunks = await asyncio.wait_for(_sparse_search(query, top_k, department), timeout=_RETRIEVAL_TIMEOUT)
        return chunks, None
    except Exception as exc:
        return [], str(exc)


# ── Main retrieval node ────────────────────────────────────────────────────

async def hybrid_retrieve(state: AgentState) -> AgentState:
    """
    Hybrid retrieval LangGraph node.

    Strategy (all in parallel where possible):
    1. Primary dense (pgvector) + primary sparse (ES BM25)
    2. HyDE dense retrieval if hyde_document is set
    3. Multi-query dense retrieval for the first 2 sub_queries
    Fallback: ES-only → pgvector-only → PostgreSQL tsquery full-text.
    """
    raw_query = state.get("raw_query", "")
    enhanced = state.get("enhanced_queries") or []
    hyde_doc = state.get("hyde_document")
    sub_queries = state.get("sub_queries") or []
    domain = (state.get("intent") or {}).get("domain")
    user_profile = state.get("user_profile")
    department = _domain_to_department(domain, user_profile)

    primary_query = enhanced[0] if enhanced else raw_query
    top_k_dense = settings.rag.top_k_dense
    top_k_sparse = settings.rag.top_k_sparse

    fallback_chain = list(state.get("fallback_chain") or [])
    errors = list(state.get("errors") or [])
    t0 = time.monotonic()

    # 1. Primary dense + sparse in parallel
    (primary_dense, dense_err), (primary_sparse, sparse_err) = await asyncio.gather(
        _safe_dense(primary_query, top_k_dense, department, "dense"),
        _safe_sparse(primary_query, top_k_sparse, department),
    )
    dense_latency_ms = int((time.monotonic() - t0) * 1000)

    if dense_err:
        logger.warning("Dense retrieval failed: %s", dense_err)
        fallback_chain.append("dense_retrieval_failed")
        errors.append({"phase": "dense_retrieval", "error_msg": dense_err, "recoverable": True})
    if sparse_err:
        logger.warning("Sparse retrieval failed: %s", sparse_err)
        fallback_chain.append("sparse_retrieval_failed")
        errors.append({"phase": "sparse_retrieval", "error_msg": sparse_err, "recoverable": True})

    all_dense: list[RetrievedChunk] = list(primary_dense)
    all_sparse: list[RetrievedChunk] = list(primary_sparse)

    # Fallback: both failed → PostgreSQL full-text
    if dense_err and sparse_err:
        logger.warning("Both retrieval systems failed — PostgreSQL full-text fallback")
        fallback_chain.append("fulltext_fallback_activated")
        try:
            ft = await asyncio.wait_for(
                _fulltext_fallback(primary_query, top_k_dense, department),
                timeout=_RETRIEVAL_TIMEOUT,
            )
            all_dense = ft
        except Exception as ft_exc:
            logger.error("Full-text fallback also failed: %s", ft_exc)
            errors.append({"phase": "fulltext_fallback", "error_msg": str(ft_exc), "recoverable": False})

    # 2. HyDE dense retrieval (best-effort, only if primary dense worked)
    hyde_results: list[RetrievedChunk] = []
    if hyde_doc and not dense_err:
        hyde_raw, _ = await _safe_dense(hyde_doc, top_k_dense // 2, department, "hyde")
        hyde_results = hyde_raw

    # 3. Multi-query dense retrieval (parallel, best-effort)
    if sub_queries and not dense_err:
        sub_tasks = [
            _safe_dense(q, top_k_dense // 2, department, "multi_query")
            for q in sub_queries[:2]
        ]
        sub_results = await asyncio.gather(*sub_tasks, return_exceptions=True)
        for res in sub_results:
            if isinstance(res, tuple) and res[1] is None:
                all_dense.extend(res[0])

    # 4. Adaptive fallback: if dense is empty and a dept filter was used, retry without it
    if not all_dense and department and not dense_err:
        logger.info(
            "Dense returned 0 results for dept='%s' — widening to all departments", department
        )
        fallback_chain.append("adaptive_dept_widen")
        widened_dense, widened_err = await _safe_dense(primary_query, top_k_dense, None, "dense_widened")
        if not widened_err and widened_dense:
            all_dense = widened_dense
        elif widened_err:
            logger.warning("Widened dense search also failed: %s", widened_err)

    sparse_latency_ms = int((time.monotonic() - t0) * 1000)

    strategies: list[str] = []
    if all_dense:
        strategies.append("dense")
    if all_sparse:
        strategies.append("sparse")
    if hyde_results:
        strategies.append("hyde")
    if "fulltext_fallback_activated" in fallback_chain:
        strategies.append("fulltext")

    retrieval_metadata: RetrievalMetadata = {
        "strategies_used": strategies,
        "fallback_activated": bool(dense_err or sparse_err),
        "fallback_reason": next(
            (x for x in reversed(fallback_chain) if "failed" in x or "fallback" in x), None
        ),
        "dense_latency_ms": dense_latency_ms,
        "sparse_latency_ms": sparse_latency_ms,
        "total_before_fusion": len(all_dense) + len(all_sparse) + len(hyde_results),
        "total_after_mmr": 0,
        "token_count_context": 0,
    }

    return {
        **state,
        "dense_chunks": all_dense,
        "sparse_chunks": all_sparse,
        "hyde_chunks": hyde_results,
        "retrieval_metadata": retrieval_metadata,
        "fallback_chain": fallback_chain,
        "errors": errors,
    }
