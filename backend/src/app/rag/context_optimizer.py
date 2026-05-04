"""
Context optimisation: dynamic-k selection, chunk stitching, token-budget enforcement,
and LLM-based compression when the budget is exceeded.
"""
from __future__ import annotations

import asyncio
import logging

from app.agents.state import AgentState, RetrievedChunk
from app.config.settings import settings

logger = logging.getLogger(__name__)

_TIKTOKEN_ENCODING = "cl100k_base"


def _count_tokens(text: str) -> int:
    try:
        import tiktoken
        enc = tiktoken.get_encoding(_TIKTOKEN_ENCODING)
        return len(enc.encode(text))
    except Exception:
        return len(text) // 4  # safe approximation


def _dynamic_k(query: str, chunks: list[RetrievedChunk]) -> int:
    """
    Choose how many chunks to include.
    Stops early when the next chunk's score is < 30 % of the top score
    (diminishing relevance), but always returns at least 1.
    Adds 1 for complex queries (> 15 words).
    """
    base_k = settings.rag.top_k_rerank
    bonus = 1 if len(query.split()) > 15 else 0

    if len(chunks) > 1:
        top_score = float(chunks[0].get("rerank_score") or chunks[0].get("rrf_score") or 1.0)
        if top_score > 0:
            for i, c in enumerate(chunks[1:], start=1):
                score = float(c.get("rerank_score") or c.get("rrf_score") or 0.0)
                if score / top_score < 0.3:
                    return max(i, 1)

    return min(len(chunks), base_k + bonus)


def _stitch_adjacent(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """
    Merge consecutive chunks from the same document (chunk_index N and N+1)
    into a single entry to improve context continuity.
    """
    if not chunks:
        return chunks

    by_doc: dict[str, list[RetrievedChunk]] = {}
    for c in chunks:
        by_doc.setdefault(c["document_id"], []).append(c)

    result: list[RetrievedChunk] = []
    consumed: set[str] = set()

    for chunk in chunks:
        cid = chunk["chunk_id"]
        if cid in consumed:
            continue

        doc_chunks = sorted(
            by_doc.get(chunk["document_id"], []),
            key=lambda c: c.get("chunk_index") or 0,
        )
        next_chunk = next(
            (c for c in doc_chunks
             if (c.get("chunk_index") or 0) == (chunk.get("chunk_index") or 0) + 1
             and c["chunk_id"] not in consumed),
            None,
        )

        if next_chunk:
            merged: RetrievedChunk = {
                **chunk,
                "content": chunk["content"].rstrip() + "\n" + next_chunk["content"].lstrip(),
            }
            result.append(merged)
            consumed.update({cid, next_chunk["chunk_id"]})
        else:
            result.append(chunk)
            consumed.add(cid)

    return result


async def _compress_context(
    query: str,
    chunks: list[RetrievedChunk],
    budget: int,
) -> list[RetrievedChunk]:
    """
    If total context tokens exceed `budget`, compress each chunk with the LLM
    until the budget is met.  Falls back to plain truncation on failure.
    """
    from app.llm.client import chat_completion
    from app.rag.prompt_templates import COMPRESSION_SYSTEM

    out: list[RetrievedChunk] = []
    remaining = budget

    for chunk in chunks:
        tokens = _count_tokens(chunk["content"])
        if tokens <= remaining:
            out.append(chunk)
            remaining -= tokens
            continue

        if remaining < 80:
            break

        target = min(remaining, 200)
        prompt = COMPRESSION_SYSTEM.format(
            max_tokens=target,
            query=query,
            context=chunk["content"],
        )
        try:
            result = await asyncio.wait_for(
                chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.0,
                    max_tokens=target,
                ),
                timeout=6.0,
            )
            compressed = str(result).strip()
        except Exception as exc:
            logger.debug("Chunk compression failed (%s) — truncating", exc)
            compressed = chunk["content"][: target * 4]

        out.append({**chunk, "content": compressed})
        remaining -= _count_tokens(compressed)
        if remaining <= 0:
            break

    return out


async def select_context(state: AgentState) -> AgentState:
    """
    Context optimisation LangGraph node.
    1. Dynamic-k — prune by score gap
    2. Stitch adjacent chunks from the same document
    3. Token-budget enforcement — compress or truncate if over limit
    """
    chunks = state.get("reranked_chunks") or []
    query = state.get("raw_query", "")

    if not chunks:
        logger.warning("select_context: no reranked chunks — empty final context")
        meta = dict(state.get("retrieval_metadata") or {})
        meta["token_count_context"] = 0
        return {**state, "final_context": [], "retrieval_metadata": meta}

    k = _dynamic_k(query, chunks)
    selected = _stitch_adjacent(chunks[:k])

    budget = settings.rag.max_context_tokens
    total = sum(_count_tokens(c["content"]) for c in selected)

    if total > budget:
        logger.debug("Context %d tokens > budget %d — compressing", total, budget)
        selected = await _compress_context(query, selected, budget)
        total = sum(_count_tokens(c["content"]) for c in selected)

    meta = dict(state.get("retrieval_metadata") or {})
    meta["token_count_context"] = total

    return {**state, "final_context": selected, "retrieval_metadata": meta}
