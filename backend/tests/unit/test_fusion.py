"""Unit tests for RAG fusion functions: RRF, normalisation, dedup, MMR."""
from __future__ import annotations

import pytest

from app.rag.fusion import dedup_chunks, mmr_selection, normalize_scores, rrf_fusion
from app.agents.state import RetrievedChunk


def _make_chunk(cid: str, score: float = 0.5, content: str = "sample text") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        document_id="doc-1",
        document_title="Test Doc",
        content=content,
        chunk_index=0,
        department=None,
        score=score,
        rrf_score=0.0,
        rerank_score=0.0,
        source="dense",
    )


# ── RRF tests ──────────────────────────────────────────────────────────────

class TestRRF:
    def test_single_list_preserves_order(self):
        chunks = [_make_chunk("a", 0.9), _make_chunk("b", 0.7), _make_chunk("c", 0.5)]
        result = rrf_fusion([chunks])
        ids = [c["chunk_id"] for c in result]
        assert ids == ["a", "b", "c"]

    def test_two_lists_merge_scores(self):
        list1 = [_make_chunk("a", 0.9), _make_chunk("b", 0.7)]
        list2 = [_make_chunk("b", 0.8), _make_chunk("c", 0.6)]
        result = rrf_fusion([list1, list2])
        id_map = {c["chunk_id"]: c["rrf_score"] for c in result}
        # "b" appears in both → should have higher RRF score than "a" or "c"
        assert id_map["b"] > id_map["a"]
        assert id_map["b"] > id_map["c"]

    def test_rrf_score_formula(self):
        k = 60
        chunk = _make_chunk("x", 0.9)
        result = rrf_fusion([[chunk]], k=k)
        expected = 1.0 / (k + 1)  # rank=0 → 1/(60+0+1)
        assert abs(result[0]["rrf_score"] - expected) < 1e-9

    def test_empty_lists_return_empty(self):
        assert rrf_fusion([]) == []
        assert rrf_fusion([[]], [[]]) == []  # type: ignore[arg-type]


# ── Normalisation tests ────────────────────────────────────────────────────

class TestNormalise:
    def test_scores_in_zero_one(self):
        chunks = [_make_chunk(str(i)) for i in range(5)]
        for i, c in enumerate(chunks):
            c["rrf_score"] = float(i)
        norm = normalize_scores(chunks)
        values = [c["rrf_score"] for c in norm]
        assert min(values) == pytest.approx(0.0)
        assert max(values) == pytest.approx(1.0)

    def test_all_same_scores_become_one(self):
        chunks = [_make_chunk(str(i)) for i in range(3)]
        for c in chunks:
            c["rrf_score"] = 0.5
        norm = normalize_scores(chunks)
        assert all(c["rrf_score"] == 1.0 for c in norm)

    def test_empty_input(self):
        assert normalize_scores([]) == []


# ── Deduplication tests ────────────────────────────────────────────────────

class TestDedup:
    def test_removes_duplicates(self):
        c1 = _make_chunk("a")
        c1["rrf_score"] = 0.3
        c2 = _make_chunk("a")
        c2["rrf_score"] = 0.8
        c3 = _make_chunk("b")
        c3["rrf_score"] = 0.5
        result = dedup_chunks([c1, c2, c3])
        assert len(result) == 2
        cids = {c["chunk_id"] for c in result}
        assert cids == {"a", "b"}
        # High-score version of "a" kept
        a_chunk = next(c for c in result if c["chunk_id"] == "a")
        assert a_chunk["rrf_score"] == pytest.approx(0.8)


# ── MMR tests ─────────────────────────────────────────────────────────────

class TestMMR:
    def test_returns_top_k(self):
        chunks = [_make_chunk(str(i), content=f"unique content {i}") for i in range(10)]
        for i, c in enumerate(chunks):
            c["rrf_score"] = 1.0 - i * 0.1
        result = mmr_selection(chunks, top_k=5)
        assert len(result) == 5

    def test_no_truncation_when_smaller_than_k(self):
        chunks = [_make_chunk(str(i)) for i in range(3)]
        result = mmr_selection(chunks, top_k=10)
        assert len(result) == 3

    def test_diversity_reduces_redundancy(self):
        """Two identical chunks should not both appear at top positions with low lambda."""
        c1 = _make_chunk("a", content="the machine belt is broken", score=0.9)
        c1["rrf_score"] = 0.9
        c2 = _make_chunk("b", content="the machine belt is broken", score=0.85)
        c2["rrf_score"] = 0.85
        c3 = _make_chunk("c", content="emergency evacuation procedure step one", score=0.7)
        c3["rrf_score"] = 0.7

        # Low lambda → diversity matters more; c3 should be preferred over near-duplicate c2
        result = mmr_selection([c1, c2, c3], top_k=2, lambda_=0.2)
        ids = [c["chunk_id"] for c in result]
        assert "a" in ids   # top relevance always included
        assert "c" in ids   # diverse content preferred
