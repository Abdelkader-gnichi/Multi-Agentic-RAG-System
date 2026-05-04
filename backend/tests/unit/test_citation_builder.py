"""Unit tests for citation extraction and span finding."""
from __future__ import annotations

import pytest

from app.rag.citation_builder import _best_span, build_citations
from app.agents.state import AgentState, RetrievedChunk


def _make_chunk(cid: str, content: str, doc_title: str = "Doc") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        document_id="doc-1",
        document_title=doc_title,
        content=content,
        chunk_index=0,
        department=None,
        score=0.8,
        rrf_score=0.8,
        rerank_score=0.8,
        source="dense",
    )


def _base_state(answer: str, chunks: list[RetrievedChunk], query: str = "test query") -> AgentState:
    return AgentState(
        session_id="s1",
        user_id="u1",
        raw_query=query,
        generated_answer=answer,
        final_context=chunks,
        errors=[],
        fallback_chain=[],
        citations=[],
        cache_hit=False,
        reflection_iter=0,
        max_reflections=2,
        pending_actions=[],
    )


class TestBestSpan:
    def test_short_text_returned_in_full(self):
        text = "hello world"
        span, start, end = _best_span(text, "world", max_chars=50)
        assert "world" in span
        assert start == 0

    def test_window_targets_keywords(self):
        prefix = "a " * 100        # 200 chars of noise
        keyword_zone = "lockout tagout procedure must be followed"
        text = prefix + keyword_zone
        span, start, _ = _best_span(text, "lockout tagout procedure", max_chars=60)
        # The window should start somewhere near the keyword zone
        assert start > 50

    def test_empty_text(self):
        span, start, end = _best_span("", "query")
        assert span == ""
        assert start is None


class TestBuildCitations:
    @pytest.mark.asyncio
    async def test_extracts_single_citation(self):
        chunk = _make_chunk("c1", "Employees get 25 days annual leave per year.")
        state = _base_state("You receive 25 days leave [1].", [chunk])
        result = await build_citations(state)
        assert len(result["citations"]) == 1
        assert result["citations"][0]["index"] == 1
        assert result["citations"][0]["chunk_id"] == "c1"
        assert result["citations"][0]["document_title"] == "Doc"

    @pytest.mark.asyncio
    async def test_extracts_multiple_citations(self):
        c1 = _make_chunk("c1", "Leave policy: 25 days.")
        c2 = _make_chunk("c2", "Maternity leave: 6 months paid.")
        state = _base_state("Annual leave is 25 days [1]. Maternity leave is 6 months [2].", [c1, c2])
        result = await build_citations(state)
        assert len(result["citations"]) == 2
        indices = {c["index"] for c in result["citations"]}
        assert indices == {1, 2}

    @pytest.mark.asyncio
    async def test_ignores_out_of_range_citations(self):
        chunk = _make_chunk("c1", "Content.")
        # Answer cites [1] (valid) and [5] (out of range)
        state = _base_state("See [1] and also [5].", [chunk])
        result = await build_citations(state)
        # Only [1] should be in citations
        assert len(result["citations"]) == 1
        assert result["citations"][0]["index"] == 1

    @pytest.mark.asyncio
    async def test_no_citations_returns_empty(self):
        chunk = _make_chunk("c1", "Content.")
        state = _base_state("This answer has no citation markers.", [chunk])
        result = await build_citations(state)
        assert result["citations"] == []

    @pytest.mark.asyncio
    async def test_deduplicates_repeated_citation(self):
        chunk = _make_chunk("c1", "Repeated source.")
        state = _base_state("See [1] for details, as noted in [1] above.", [chunk])
        result = await build_citations(state)
        assert len(result["citations"]) == 1
