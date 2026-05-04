"""Unit tests for context optimisation: dynamic-k, chunk stitching, token counting."""
from __future__ import annotations

import pytest

from app.rag.context_optimizer import _count_tokens, _dynamic_k, _stitch_adjacent
from app.agents.state import RetrievedChunk


def _chunk(cid: str, doc_id: str = "d1", idx: int = 0, content: str = "text", score: float = 0.8) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        document_id=doc_id,
        document_title="Doc",
        content=content,
        chunk_index=idx,
        department=None,
        score=score,
        rrf_score=score,
        rerank_score=score,
        source="dense",
    )


class TestCountTokens:
    def test_empty_string_returns_zero(self):
        assert _count_tokens("") == 0

    def test_short_text(self):
        assert _count_tokens("hello world") > 0

    def test_longer_text_has_more_tokens(self):
        short = _count_tokens("hi")
        long_ = _count_tokens("the quick brown fox jumps over the lazy dog " * 5)
        assert long_ > short


class TestDynamicK:
    def test_respects_top_k_setting(self):
        from app.config.settings import settings
        chunks = [_chunk(str(i), score=0.9 - i * 0.01) for i in range(20)]
        k = _dynamic_k("simple query", chunks)
        assert k <= settings.rag.top_k_rerank + 1  # allows complexity bonus

    def test_stops_at_score_dropoff(self):
        # Chunks: first has score 0.9, rest have score 0.1 (big drop)
        chunks = [_chunk("a", score=0.9)]
        for i in range(10):
            c = _chunk(str(i + 1), score=0.1)
            c["rerank_score"] = 0.1
            chunks.append(c)
        chunks[0]["rerank_score"] = 0.9
        k = _dynamic_k("query", chunks)
        # Should stop before including all low-score chunks
        assert k <= 3  # score 0.1/0.9 ≈ 0.11 < 0.3 threshold

    def test_single_chunk_returns_one(self):
        assert _dynamic_k("query", [_chunk("a")]) == 1

    def test_complex_query_adds_bonus(self):
        from app.config.settings import settings
        chunks = [_chunk(str(i), score=0.9) for i in range(20)]
        short_k = _dynamic_k("short query", chunks)
        long_q = "how do I report a machine failure and what is the procedure for contacting maintenance"
        long_k = _dynamic_k(long_q, chunks)
        assert long_k >= short_k


class TestStitchAdjacent:
    def test_adjacent_chunks_merged(self):
        c0 = _chunk("c0", doc_id="d1", idx=0, content="first part")
        c1 = _chunk("c1", doc_id="d1", idx=1, content="second part")
        result = _stitch_adjacent([c0, c1])
        assert len(result) == 1
        assert "first part" in result[0]["content"]
        assert "second part" in result[0]["content"]

    def test_non_adjacent_not_merged(self):
        c0 = _chunk("c0", doc_id="d1", idx=0, content="first")
        c2 = _chunk("c2", doc_id="d1", idx=2, content="third")
        result = _stitch_adjacent([c0, c2])
        assert len(result) == 2

    def test_different_docs_not_merged(self):
        c0 = _chunk("c0", doc_id="d1", idx=0, content="doc1 chunk")
        c1 = _chunk("c1", doc_id="d2", idx=1, content="doc2 chunk")
        result = _stitch_adjacent([c0, c1])
        assert len(result) == 2

    def test_empty_input(self):
        assert _stitch_adjacent([]) == []

    def test_preserves_chunk_id_of_primary(self):
        c0 = _chunk("primary", doc_id="d1", idx=0, content="A")
        c1 = _chunk("next", doc_id="d1", idx=1, content="B")
        result = _stitch_adjacent([c0, c1])
        assert result[0]["chunk_id"] == "primary"
