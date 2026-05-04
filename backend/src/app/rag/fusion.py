"""
Result fusion: Reciprocal Rank Fusion, score normalisation,
deduplication, and Maximal Marginal Relevance.
"""
from __future__ import annotations

import math
import logging
from collections import defaultdict

from app.agents.state import AgentState, RetrievedChunk
from app.config.settings import settings

logger = logging.getLogger(__name__)


def rrf_fusion(
    chunks_lists: list[list[RetrievedChunk]],
    k: int = 60,
) -> list[RetrievedChunk]:
    """
    Reciprocal Rank Fusion across multiple ranked lists.
    score(d) = Σ_i  1 / (k + rank_i(d))
    """
    scores: dict[str, float] = defaultdict(float)
    canonical: dict[str, RetrievedChunk] = {}

    for chunks in chunks_lists:
        for rank, chunk in enumerate(chunks):
            cid = chunk["chunk_id"]
            scores[cid] += 1.0 / (k + rank + 1)
            if cid not in canonical:
                canonical[cid] = chunk

    ranked = sorted(scores.keys(), key=lambda c: scores[c], reverse=True)
    return [{**canonical[cid], "rrf_score": scores[cid]} for cid in ranked]


def normalize_scores(
    chunks: list[RetrievedChunk],
    score_field: str = "rrf_score",
) -> list[RetrievedChunk]:
    """Min-max normalise scores to [0, 1]."""
    if not chunks:
        return chunks
    vals = [float(c.get(score_field) or 0.0) for c in chunks]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return [{**c, score_field: 1.0} for c in chunks]
    return [
        {**c, score_field: (float(c.get(score_field) or 0.0) - lo) / (hi - lo)}
        for c in chunks
    ]


def dedup_chunks(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Remove duplicate chunk IDs, keeping the highest-scored copy."""
    seen: dict[str, RetrievedChunk] = {}
    for chunk in chunks:
        cid = chunk["chunk_id"]
        existing_score = float(seen[cid].get("rrf_score") or 0.0) if cid in seen else -1.0
        if float(chunk.get("rrf_score") or 0.0) > existing_score:
            seen[cid] = chunk
    return list(seen.values())


def mmr_selection(
    chunks: list[RetrievedChunk],
    top_k: int,
    lambda_: float = 0.7,
) -> list[RetrievedChunk]:
    """
    Maximal Marginal Relevance.
    λ → 1.0 : pure relevance.  λ → 0.0 : pure diversity.
    Diversity is approximated by Jaccard similarity on bag-of-words.
    """
    if len(chunks) <= top_k:
        return chunks

    def _jaccard(a: str, b: str) -> float:
        sa, sb = set(a.lower().split()), set(b.lower().split())
        if not sa or not sb:
            return 0.0
        return len(sa & sb) / len(sa | sb)

    selected: list[RetrievedChunk] = []
    remaining = list(chunks)

    while len(selected) < top_k and remaining:
        if not selected:
            best = max(remaining, key=lambda c: float(c.get("rrf_score") or 0.0))
        else:
            selected_texts = [s["content"] for s in selected]
            best, best_score = None, -math.inf
            for candidate in remaining:
                relevance = float(candidate.get("rrf_score") or 0.0)
                redundancy = max(_jaccard(candidate["content"], t) for t in selected_texts)
                score = lambda_ * relevance - (1.0 - lambda_) * redundancy
                if score > best_score:
                    best_score, best = score, candidate
            if best is None:
                break

        selected.append(best)
        remaining.remove(best)

    return selected


async def fuse_and_rank(state: AgentState) -> AgentState:
    """
    Fusion LangGraph node.
    RRF → normalise → dedup → MMR.
    Passes a 4× reranker pool to give the cross-encoder room to work.
    """
    dense = state.get("dense_chunks") or []
    sparse = state.get("sparse_chunks") or []
    hyde = state.get("hyde_chunks") or []

    if not dense and not sparse and not hyde:
        logger.warning("Fusion: no chunks to process")
        return {**state, "fused_chunks": []}

    lists: list[list[RetrievedChunk]] = []
    for lst, label in [(dense, "dense"), (sparse, "sparse"), (hyde, "hyde")]:
        if lst:
            lists.append(sorted(lst, key=lambda c: float(c.get("score") or 0.0), reverse=True))

    fused = rrf_fusion(lists, k=settings.rag.rrf_k)
    fused = normalize_scores(fused)
    fused = dedup_chunks(fused)

    pre_mmr = len(fused)

    reranker_pool = settings.rag.top_k_rerank * 4
    fused = mmr_selection(fused, top_k=reranker_pool, lambda_=settings.rag.mmr_lambda)

    meta = dict(state.get("retrieval_metadata") or {})
    meta["total_after_mmr"] = len(fused)

    logger.debug(
        "Fusion: %d raw chunks → %d after dedup → %d after MMR",
        len(dense) + len(sparse) + len(hyde), pre_mmr, len(fused),
    )

    return {**state, "fused_chunks": fused, "retrieval_metadata": meta}
